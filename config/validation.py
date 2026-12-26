import os
import re

def validate_config(config):
    """Validates config settings after applying user-provided arguments."""
    
    input_dir = config["input_dir"]
    output_dir = config["output_dir"]
    final_output_file = config["final_output_file"]

    # Check if input directory exists
    if not os.path.isdir(input_dir):
        raise ValueError(f"❌ Input directory does not exist: {input_dir}")

    ts_fontfile = config["ts_fontfile"]
    if ts_fontfile and not os.path.isfile(ts_fontfile):
        raise ValueError(f"❌ Font file does not exist: {ts_fontfile}")

    # Keep the finished movie away from the originals, so it can't overwrite one
    # or get picked up as a clip on the next run
    if is_same_dir(input_dir, output_dir):
        raise ValueError(f"❌ Output directory must be different from the input directory: {output_dir}")

    # Ensure output directory can be created
    create_output_dir(output_dir)

    # Validate output video filename
    if not is_valid_filename(final_output_file):
        raise ValueError(f"❌ Invalid output video filename: {final_output_file}. Avoid using special characters.")

    numeric_configs = ["width", "height", "fps", "ts_duration", "ts_fontsize", "ts_padding"]

    for name in numeric_configs:
        value = config[name]
        if value is not None and (not isinstance(value, int) or value <= 0):
            raise ValueError(f"❌ Invalid value for {name}: {value}. Must be a number greater than 0.")

    
def is_same_dir(path_a, path_b):
    """Check if two paths lead to the same directory."""

    return os.path.normcase(os.path.realpath(path_a)) == os.path.normcase(os.path.realpath(path_b))


def create_output_dir(output_dir):
    """Create the output directory if needed. Files already in it are left alone."""
    
    if not os.path.isabs(output_dir):  
        raise ValueError(f"❌ Output directory is not a valid absolute path: {output_dir}")
        
    print(f"📁 Output folder: {output_dir}")
    try:
        os.makedirs(output_dir, exist_ok=True)
    except Exception as e:
        raise ValueError(f"❌ Failed to create output directory: {output_dir}. Error: {e}")


def is_valid_filename(filename):
    """Check if the filename is valid (no special characters except dashes/underscores)."""
    
    return re.match(r'^[\w\-. ]+$', filename) is not None
