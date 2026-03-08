"""
Code Generation Tasks
---------------------
Creates CrewAI tasks for framework analysis and Playwright JS code generation.
No recording dependency.  JavaScript only.
"""
import os
import yaml


def _load_task_config(key: str) -> dict:
    yaml_path = os.path.join(os.path.dirname(__file__), "task.yaml")
    with open(yaml_path, "r") as fh:
        return yaml.safe_load(fh)[key]


def create_analyze_framework_task(
    agent,
    framework_path: str,
    page_object_code: str,
    test_file_code: str,
    helper_code: str,
    config_code: str,
):
    """
    Create a task that analyzes the target JS framework's conventions.
    Returns a CrewAI Task whose output is a JSON summary.
    """
    from crewai import Task

    cfg = _load_task_config("analyze_framework")
    description = cfg["description"].format(
        framework_path=framework_path,
        page_object_code=page_object_code,
        test_file_code=test_file_code,
        helper_code=helper_code,
        config_code=config_code,
    )
    return Task(
        description=description,
        expected_output=cfg["expected_output"],
        agent=agent,
    )


def create_generate_playwright_code_task(
    agent,
    test_case_id: str,
    test_case_title: str,
    test_steps: list,
    expected_results: list,
    framework_analysis: str,
    existing_page_code: str,
    target_page_path: str,
    target_test_path: str,
    preconditions: str = "",
    test_data: str = "",
):
    """
    Create a task that generates Playwright JS code for a single test case.
    Uses framework analysis to match conventions exactly and existing page
    code to avoid duplicating selectors/methods (DRY).
    """
    from crewai import Task

    cfg = _load_task_config("generate_playwright_code")

    steps_text = (
        "\n".join(f"  {i}. {s}" for i, s in enumerate(test_steps, 1))
        if test_steps
        else "No steps provided"
    )
    expected_text = (
        "\n".join(f"  {i}. {r}" for i, r in enumerate(expected_results, 1))
        if expected_results
        else "No expected results provided"
    )

    description = cfg["description"].format(
        test_case_id=test_case_id,
        test_case_title=test_case_title,
        preconditions=preconditions or "None",
        test_steps=steps_text,
        expected_results=expected_text,
        test_data=test_data or "None",
        framework_analysis=framework_analysis,
        existing_page_code=existing_page_code,
        target_page_path=target_page_path,
        target_test_path=target_test_path,
    )

    return Task(
        description=description,
        expected_output=cfg["expected_output"],
        agent=agent,
        output_file=cfg.get("output_file"),
    )
