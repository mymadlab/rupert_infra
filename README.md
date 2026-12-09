# rupert-infra
Responsible for deploying Ruperts infrastructure

## Ansible Info

### Vault

You will need to generated an encrypted ansible vault and store the value of ansible_become_pass.

```bash
# Create vault and add values for airnow_api_token, ansible_become_pass, tinytuya_api_key, and tinytuya_api_secret
ansible-vault create inventories/<env>/group_vars/all/vault.yaml
```

```bash
# Store the value for ansible_become_pass
ansible-vault edit inventories/<env>/group_vars/all/vault.yaml
```

```bash
# Decrypt and view the vault in plain text
ansible-vault view inventories/<env>/group_vars/all/vault.yaml
```

### Version updates

Many software and library versions can be updated by editing the values in playbooks/group_vars/all.yaml

### Kafka dead-letter topic

Each environment sets `kafka_dead_letter_topic` to a key in `kafka_topics`.
The generated configuration includes the setting. The full installation and core
playbooks run the topic initializer once after Kafka and the virtual environment
are installed, and before application services start. Provisioning failures stop
the deployment; check mode skips it. Standalone service deployments require
topics to have been initialized already. Update both values together if
renaming the destination. The initializer creates topics with replication factor
one; configure a suitably replicated topic and `min.insync.replicas` separately
when broker-failure durability is required. The configured
`rupert_prosumer_branch` must include the updated topic initializer and consumer
implementation before running deployment.

When the selected prosumer source no longer contains its top-level shims, the
virtual-environment deployment also downloads `rupert_config` and
`rupert_logger`. Their branches default to `main` and can be overridden with
`rupert_config_branch` and `rupert_logger_branch`. Publish those branches
before deploying a prosumer branch that depends on the standalone packages.
When upgrading an existing copied installation, obsolete top-level shims and
nested prosumer modules are removed if the selected source no longer includes
them. Coordinate deployment of a Flask branch that imports `RupertLogger`
from `rupert_logger` with the prosumer branch that removes the old exports.

The deployment configuration regression uses Behave, Ansible, and an importable
`rupert_prosumer`, `rupert_config`, and `rupert_logger` checkouts. Run `python -m behave features/deployment_config.feature`
with the checkouts on `PYTHONPATH`, or install the standalone packages first.

### Basic ansible usage commands to deploy

```bash
# Check for what updates may occur
ansible-playbook -i inventories/<env> playbooks/<playbook>.yaml --check 
```

```bash
# Install a playbook
ansible-playbook -i inventories/<env> playbooks/<playbook>.yaml
```

```bash
# Uninstall a playbook
ansible-playbook -i inventories/<env> playbooks/<playbook>.yaml -e deploy=absent
```

```bash
# Install everything
ansible-playbook -i inventories/<env> playbooks/install.yaml
```

```bash
# Uninstall everything
ansible-playbook -i inventories/<env> playbooks/uninstall.yaml
```

## Rupert Infrastructure Dependencies

These Ansible playbooks are meant to be used against Raspberry PI 4 hardware running Ubuntu 24.04.

### System Packages

- Python 3.12
- Python3.12 Venv
- Open JDK 2.1 JRE Headless
- VLC Media Player

### Other Software

- Kafka 2.13-4.20
- Unit

### Python Modules

- [beartype ~= 0.22.0](https://pypi.org/project/beartype/)
- [confluent_kafka ~= 2.14.0](https://pypi.org/project/confluent-kafka/)
- [flask ~= 3.1.0](https://pypi.org/project/Flask/)
- [python-vlc ~= 3.0.0](https://pypi.org/project/python-vlc/)
- [tinytuya ~= 1.17.0](https://pypi.org/project/tinytuya/)
- [loguru ~= 0.7.0](https://github.com/Delgan/loguru)

## Gists

These are just some additional information saved in an easy place to access and update.  Anything from how something works to commands I found useful.

- [Ansible](https://gist.github.com/biggiebk/82a6a10b1ea1b4f39f0c248f4417685a)
- [Kafka](https://gist.github.com/biggiebk/ee08bec483732e4a19d7c067e0a1c708)
- [Unit](https://gist.github.com/biggiebk/a50952a5ad2fe537ef6fb4834f707ffe)
