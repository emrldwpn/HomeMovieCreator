import shutil

def cleanup_temp_files(temp_dir):
    """
    Deletes the temporary folder that this run created for its processed clips.
    
    :param temp_dir: Path to the temporary folder.
    """
    
    try:
        shutil.rmtree(temp_dir)
        print(f"🗑️ Deleted temporary folder: {temp_dir}")

    except OSError as cleanup_error:
        print(f"❌ Error during cleanup: {cleanup_error}")
