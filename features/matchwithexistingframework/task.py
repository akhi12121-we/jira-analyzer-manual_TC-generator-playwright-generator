"""
Framework Matching Task
-----------------------
Task for matching generated code with existing framework.
"""

import os
import yaml
from crewai import Task


def create_match_with_framework_task(agent, framework_path: str, existing_framework_code: str, generated_code: str):
    """
    Create task for matching generated code with existing framework.
    
    Args:
        agent: The framework matcher agent
        framework_path: Path to the framework root
        existing_framework_code: Code from existing framework files
        generated_code: Newly generated code to validate
        
    Returns:
        Task: The matching task instance
    """
    # Load configuration from YAML
    yaml_path = os.path.join(os.path.dirname(__file__), 'task.yaml')
    with open(yaml_path, 'r') as file:
        config = yaml.safe_load(file)['match_with_existing_framework']
    
    description = config['description'].format(
        framework_path=framework_path,
        existing_framework_code=existing_framework_code,
        generated_code=generated_code
    )
    
    return Task(
        description=description,
        expected_output=config['expected_output'],
        agent=agent,
        output_file=config.get('output_file')
    )

