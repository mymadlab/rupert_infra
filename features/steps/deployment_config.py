# pylint: disable=missing-module-docstring,missing-function-docstring,not-callable
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import yaml
from behave import then
from rupert_prosumer import RupertProsumer
from init_topics import initialize_topics


ROOT = Path(__file__).resolve().parents[2]


@then("the rendered {environment} configuration provisions and accepts the dead-letter topic")
def rendered_config(_context, environment):
	inventory = ROOT / 'inventories' / environment / 'group_vars' / 'all' / 'main.yaml'
	template = ROOT / 'playbooks' / 'templates' / 'rupert_config.json.j2'
	with tempfile.TemporaryDirectory() as directory:
		output = Path(directory) / 'config.json'
		result = subprocess.run([
			sys.executable, '-m', 'ansible.cli.adhoc', 'localhost', '-i', 'localhost,', '-c', 'local',
			'-m', 'ansible.builtin.template', '-a', f'src={template} dest={output}',
			'-e', f'ansible_python_interpreter={sys.executable}',
			'-e', f'@{inventory}', '-e', f'logging_directory={directory}',
			'-e', 'logging_rotation=10 MB', '-e', 'logging_retention=7 days',
			'-e', 'logging_level=INFO',
		], cwd=ROOT, env=dict(os.environ, ANSIBLE_ASK_VAULT_PASS='False'),
			capture_output=True, text=True, timeout=60, check=False)
		assert result.returncode == 0, result.stdout + result.stderr
		config = json.loads(output.read_text(encoding='utf-8'))
		name = config['kafka']['topics'][config['kafka']['dead_letter_topic']]
		admin = MagicMock()
		admin.list_topics.return_value.topics = {}
		with patch('init_topics.AdminClient', return_value=admin):
			initialize_topics(config)
		created = admin.create_topics.call_args.kwargs['new_topics']
		assert name in [topic.topic for topic in created]
		client = RupertProsumer(str(output))
		client.stop()
		with patch('rupert_prosumer.rupert_prosumer.Consumer') as consumer, \
			 patch('rupert_prosumer.rupert_prosumer.RupertLogger'):
			client.listen(next(key for key in config['kafka']['topics'] if key != 'dead_letter'))
			consumer.return_value.subscribe.assert_called_once()
			consumer.return_value.close.assert_called_once()


@then("the installation workflow invokes the topic initializer safely")
def provisioning_workflow(_context):
	play = yaml.safe_load((ROOT / 'playbooks/install.yaml').read_text(encoding='utf-8'))[0]
	tasks = play['tasks']
	names = [task.get('include_tasks') for task in tasks]
	index = names.index('tasks/install/kafka-topics.yaml')
	assert names.index('tasks/install/rupert-venv.yaml') < index
	assert index < names.index('tasks/install/rap.yaml')
	assert index < names.index('tasks/install/rds.yaml')
	assert tasks[index]['run_once'] is True
	assert play['any_errors_fatal'] is True
	core = yaml.safe_load((ROOT / 'playbooks/core.yaml').read_text(encoding='utf-8'))[0]['tasks']
	assert any(task.get('import_tasks') == 'tasks/install/kafka-topics.yaml'
			   and task.get('when') == "deploy == 'present'" for task in core)

	with tempfile.TemporaryDirectory() as directory:
		root = Path(directory)
		app = root / 'app'
		(app / 'rupert_venv/bin').mkdir(parents=True)
		(app / 'bin').mkdir()
		(app / 'cfg').mkdir()
		initializer = Path(__file__).resolve().parents[3] / 'rupert_prosumer/init_topics.py'
		(app / 'bin/init_topics.py').symlink_to(initializer)
		(app / 'cfg/rupert_config.json').write_text(json.dumps({
			'kafka': {'connection': {}, 'topics': {'source': 'source-topic', 'dlq': 'dead-letter'}}
		}), encoding='utf-8')
		shim = app / 'rupert_venv/bin/python'
		shim.write_text(f"""#!{sys.executable}
import json, pathlib, runpy, sys, types
import confluent_kafka
import confluent_kafka.admin
root = pathlib.Path({str(root)!r})
with (root / 'calls').open('a', encoding='utf-8') as calls:
    calls.write(json.dumps(sys.argv[1:]) + '\\n')
class Admin:
    def __init__(self, _config): pass
    def list_topics(self, timeout):
        if (root / 'fail').exists():
            raise confluent_kafka.KafkaException('broker unavailable')
        names = json.loads((root / 'topics').read_text()) if (root / 'topics').exists() else []
        return types.SimpleNamespace(topics={{name: None for name in names}})
    def create_topics(self, new_topics, validate_only):
        (root / 'topics').write_text(json.dumps([topic.topic for topic in new_topics]))
        return {{topic.topic: types.SimpleNamespace(result=lambda: None) for topic in new_topics}}
confluent_kafka.admin.AdminClient = Admin
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
""", encoding='utf-8')
		shim.chmod(0o755)
		playbook = root / 'test.yaml'
		playbook.write_text(yaml.safe_dump([{
			'hosts': 'all', 'gather_facts': False, 'any_errors_fatal': True,
			'vars': {'app_directory': str(app), 'ansible_connection': 'local',
					 'ansible_python_interpreter': sys.executable},
			'tasks': [{'include_tasks': str(ROOT / 'playbooks/tasks/install/kafka-topics.yaml'),
					   'run_once': True}]
		}]), encoding='utf-8')
		def run(*options):
			return subprocess.run([
				sys.executable, '-m', 'ansible.cli.playbook', '-i', 'first,second,',
				str(playbook), *options
			], cwd=ROOT, env=dict(os.environ, ANSIBLE_ASK_VAULT_PASS='False'),
				capture_output=True, text=True, timeout=90, check=False)
		result = run()
		assert result.returncode == 0 and 'changed=1' in result.stdout, result.stdout + result.stderr
		assert set(json.loads((root / 'topics').read_text())) == {'source-topic', 'dead-letter'}
		calls = (root / 'calls').read_text().splitlines()
		assert len(calls) == 1
		assert json.loads(calls[0]) == [str(app / 'bin/init_topics.py'), '--config-file',
										 str(app / 'cfg/rupert_config.json')]
		result = run()
		assert result.returncode == 0 and 'changed=0' in result.stdout, result.stdout + result.stderr
		assert len((root / 'calls').read_text().splitlines()) == 2
		result = run('--check')
		assert result.returncode == 0, result.stdout + result.stderr
		assert len((root / 'calls').read_text().splitlines()) == 2
		(root / 'fail').touch()
		result = run()
		assert result.returncode != 0 and 'broker unavailable' in result.stdout, (
			result.stdout + result.stderr
		)
