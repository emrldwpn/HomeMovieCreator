from video.video_processing import combine_videos, create_temp_dir, process_and_standardize_videos

if __name__ == "__main__":
    temp_dir = create_temp_dir()
    video_files, failed = process_and_standardize_videos(temp_dir)
    combine_videos(temp_dir, video_files)

    if failed:
        print(f"⚠️ NOT in the movie, because of the errors above: {', '.join(failed)}")
