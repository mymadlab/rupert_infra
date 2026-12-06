Feature: Deployed Kafka configuration

	Scenario Outline: An inventory provides a provisioned dead-letter topic to consumers
		Then the rendered <environment> configuration provisions and accepts the dead-letter topic

		Examples:
			| environment |
			| dev         |
			| prod        |

	Scenario: Installation provisions topics once before starting services
		Then the installation workflow invokes the topic initializer safely

	Scenario: Standalone modules are installed when the prosumer is upgraded
		Then the virtual environment installs standalone modules and handles old shims
