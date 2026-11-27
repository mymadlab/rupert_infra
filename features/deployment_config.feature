Feature: Deployed Kafka configuration

	Scenario Outline: An inventory provides a provisioned dead-letter topic to consumers
		Then the rendered <environment> configuration provisions and accepts the dead-letter topic

		Examples:
			| environment |
			| dev         |
			| prod        |

	Scenario: Installation provisions topics once before starting services
		Then the installation workflow invokes the topic initializer safely
