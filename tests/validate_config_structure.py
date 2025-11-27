"""Validate the configuration file structure without running it.

This script checks that the config.py file has proper structure.
"""

import re
from pathlib import Path


def validate_config():
    """Validate config.py structure."""
    print("Validating configuration structure...\n")

    config_path = Path(__file__).parent.parent / "shared" / "config.py"

    if not config_path.exists():
        print(f"❌ Config file not found: {config_path}")
        return False

    content = config_path.read_text()

    checks = {
        "RedisConfig": False,
        "QdrantConfig": False,
        "ModelConfig": False,
        "VideoConfig": False,
        "LLMConfig": False,
        "AppConfig": False,
        "env_file=": 0,
        "env_prefix=": 0,
        "get_config()": False,
    }

    # Check for classes
    for cls_name in ["RedisConfig", "QdrantConfig", "ModelConfig", "VideoConfig", "LLMConfig", "AppConfig"]:
        if f"class {cls_name}" in content:
            checks[cls_name] = True
            print(f"   ✓ Found class: {cls_name}")

    # Count env_file and env_prefix
    checks["env_file="] = content.count('env_file=')
    checks["env_prefix="] = content.count('env_prefix=')

    # Check for get_config function
    if "def get_config()" in content:
        checks["get_config()"] = True
        print(f"   ✓ Found function: get_config()")

    env_file_count = checks["env_file="]
    env_prefix_count = checks["env_prefix="]

    print(f"\n📊 Configuration Analysis:")
    print(f"   env_file declarations: {env_file_count} (should be 6+)")
    print(f"   env_prefix declarations: {env_prefix_count} (should be 6+)")

    # Summary
    all_classes_found = all(checks[k] for k in ["RedisConfig", "QdrantConfig", "ModelConfig", "VideoConfig", "LLMConfig", "AppConfig"])
    has_env_files = checks["env_file="] >= 6
    has_get_config = checks["get_config()"]

    print("\n" + "=" * 60)
    if all_classes_found and has_env_files and has_get_config:
        print("✅ Configuration structure is valid!")
        print("   All required classes present")
        print("   All configs have env_file settings")
        print("   get_config() function available")
    else:
        print("⚠️  Configuration structure has issues:")
        if not all_classes_found:
            print("   - Missing some config classes")
        if not has_env_files:
            print("   - Some configs missing env_file settings")
        if not has_get_config:
            print("   - Missing get_config() function")

    print("=" * 60)

    # Show example usage
    print("\n📖 To use the configuration:")
    print("   1. Create .env file: cp .env.example .env")
    print("   2. Edit .env with your settings")
    print("   3. In your code:")
    print("      from shared.config import get_config")
    print("      config = get_config()")
    print("      print(config.redis.host)")

    return all_classes_found and has_env_files and has_get_config


if __name__ == "__main__":
    import sys
    success = validate_config()
    sys.exit(0 if success else 1)
