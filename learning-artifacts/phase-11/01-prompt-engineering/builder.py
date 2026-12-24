from prompt_patterns import PROMPT_PATTERNS


def build_prompt(pattern_name, variables, system_override=None):
    """
    Constructs a prompt based on the specified pattern and variables.

    Args:
        pattern_name (str): The name of the prompt pattern to use.
        variables (dict): A dictionary of variable names and their corresponding values.
        system_override (str, optional): A string to override the system message for the prompt.

    Returns:
        dict: A dictionary containing the constructed prompt components.
    """
    pattern = PROMPT_PATTERNS.get(pattern_name)
    if not pattern:
        raise ValueError(f"Pattern '{pattern_name}' not found in PROMPT_PATTERNS.")

    missing = [var for var in pattern["variables"] if var not in variables]
    if missing:
        raise ValueError(
            f"Missing variables for pattern '{pattern_name}': {', '.join(missing)}"
        )

    rendered = pattern["template"].format(**variables)

    system = system_override or f"You are an AI assistant using the {pattern['name']}."

    return {
        "system": system,
        "user": rendered,
        "temperature": pattern["temperature"],
        "pattern": pattern_name,
        "metadata": {
            "description": pattern["description"],
            "variables": list(variables.keys()),
        },
    }


if __name__ == "__main__":
    p = build_prompt(
        "persona",
        {
            "role": "a senior Python developer",
            "experience": "10 years of backend work",
            "style": "concise",
            "priority": "readability",
            "task": "Review this function for bugs.",
        },
    )
    print(p["system"])
    print("---")
    print(p["user"])
