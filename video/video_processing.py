import os
import ffmpeg
from datetime import datetime
from .cleanup import cleanup_temp_files
from config import settings
from utils.video_utils import get_rotation_info, is_video_vertical
from utils.timestamp_utils import extract_date_from_filename, extract_time_from_filename

VIDEO_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".wmv")

def create_temp_dir():
    """Creates a new folder for this run's processed clips, inside the output folder."""

    temp_dir = os.path.join(settings["output_dir"], f"temp_{datetime.now():%Y%m%d_%H%M%S}")
    os.mkdir(temp_dir)

    return temp_dir


def process_and_standardize_videos(temp_dir):
    """
    Converts every clip to the same frame size, frame rate, and audio format, so they can be joined.

    :param temp_dir: The folder to save the processed clips in.
    :return: List of processed clips in order, and list of filenames that failed.
    """

    processed = []
    failed = []

    for filename in sorted(os.listdir(settings["input_dir"])):
        if not filename.lower().endswith(VIDEO_EXTENSIONS):
            continue

        input_path = os.path.join(settings["input_dir"], filename)

        # Every processed clip is an MP4, whatever the original was
        output_name = filename if filename.lower().endswith(".mp4") else f"{filename}.mp4"
        output_path = os.path.join(temp_dir, output_name)

        print(f"📌 Processing: {filename}")

        try:
            # Extract video metadata
            probe = ffmpeg.probe(input_path)
            video_stream = next((s for s in probe['streams'] if s['codec_type'] == 'video'), None)
            if not video_stream:
                print(f"❌ No video stream found in {filename}")
                failed.append(filename)
                continue

            width, height = int(video_stream['width']), int(video_stream['height'])
            rotation, displaymatrix = get_rotation_info(video_stream)
            is_vertical = is_video_vertical(width, height, rotation, displaymatrix)

            print(f"📏 Resolution: {width}x{height}, Rotation: {rotation}°, Is Vertical: {is_vertical}")

            source = ffmpeg.input(input_path)
            video = source.filter('fps', fps=settings["fps"], round='up')
            video = fit_to_frame(filename, video)

            # Clips can only be joined if they all have one audio track in the same format
            output_args = {}
            if any(s['codec_type'] == 'audio' for s in probe['streams']):
                audio = source['a:0']
            else:
                print(f"🔇 No sound in {filename}, adding silence")
                audio = ffmpeg.input("anullsrc=r=48000:cl=stereo", f="lavfi")
                output_args["shortest"] = None

            # Encode and save the processed file
            ffmpeg.output(
                video, audio, output_path,
                vcodec="libx264", crf=18, preset="slow",
                acodec="aac", audio_bitrate="192k", ar=48000, ac=2, pix_fmt="yuv420p", format="mp4",
                **{'bsf:v': 'h264_metadata=sample_aspect_ratio=1/1'}, **output_args
            ).run(overwrite_output=True)
            processed.append(output_path)
            print(f"✅ Processed: {filename}")

        except ffmpeg.Error as e:
            print(f"❌ Error processing {filename}: {e.stderr.decode() if e.stderr else 'No detailed error message'}")
            failed.append(filename)

    print(f"🎬 Processed {len(processed)} of {len(processed) + len(failed)} videos")

    return processed, failed


def fit_to_frame(filename, video):
    """
    Scales the video to fit the target frame without stretching it, fills the rest with black bars,
    and adds the timestamp.

    :param filename: The filename of the video, which the timestamp is read from.
    :param video: The video stream to fit.
    """

    width, height = settings["width"], settings["height"]

    # Shape of the picture as displayed. Rounding to even numbers is needed for yuv420p.
    shape = "(iw*sar/ih)"
    video = video.filter(
        'scale',
        f"2*round(min({width},{height}*{shape})/2)",
        f"2*round(min({height},{width}/{shape})/2)"
    )
    video = video.filter('setsar', '1/1')  # Ensure square pixels

    # The timestamp goes between the two steps, to sit in the right-hand corner of the frame for
    # vertical videos, and on the picture rather than the bottom bar for extra-wide ones
    video = video.filter('pad', width, 'ih', '(ow-iw)/2', 0, color='black')
    video = add_timestamp_to_video(filename, video)
    video = video.filter('pad', width, height, 0, '(oh-ih)/2', color='black')

    return video


def add_timestamp_to_video(filename, video):
    """
    Adds a timestamp overlay to the video.
    
    :param filename: The filename of the video to add the timestamp to.
    :param video: The video stream to apply to the timestamp to.
    """

    try:
        date = extract_date_from_filename(filename)
        time = extract_time_from_filename(filename)
    except ValueError as e:
        print(f"❌ Error parsing datetime from {filename}: {e}")
        return video  # Return original video if timestamp extraction fails

    duration_str = str(settings["ts_duration"])
    date_y = f"h-{settings["ts_fontsize"] * 2 + settings["ts_padding"]}"
    time_y = f"h-{settings["ts_fontsize"] + settings["ts_padding"]}"

    font = {"fontfile": settings["ts_fontfile"]} if settings["ts_fontfile"] else {}

    video = video.filter(
        "drawtext", text=date, fontcolor="white", fontsize=settings["ts_fontsize"],
        x="w-text_w-10", y=date_y, enable=f"lte(t,{duration_str})", **font
    )
    video = video.filter(
        "drawtext", text=time, fontcolor="white", fontsize=settings["ts_fontsize"],
        x="w-text_w-10", y=time_y, enable=f"lte(t,{duration_str})", **font
    )

    return video


def combine_videos(temp_dir, video_files):
    """
    Combines all processed videos into one final output file.

    :param temp_dir: The folder with the processed clips, deleted once the movie is saved.
    :param video_files: List of processed clips, in order.
    """

    if not video_files:
        print("No video files found to combine.")
        cleanup_temp_files(temp_dir)
        return

    concat_file_path = os.path.join(temp_dir, "videos.txt")
    with open(concat_file_path, "w", encoding="utf-8") as concat_file:
        for video in video_files:
            escaped = video.replace("'", "'\\''")
            concat_file.write(f"file '{escaped}'\n")

    try:
        ffmpeg.input(concat_file_path, format="concat", safe=0).output(
            os.path.join(settings["output_dir"], settings["final_output_file"]), c="copy"
        ).run(overwrite_output=True)
        print(f"✅ Combined video saved as: {settings["final_output_file"]}")
        cleanup_temp_files(temp_dir)

    except ffmpeg.Error as e:
        print(f"❌ Error combining videos: {e.stderr.decode() if e.stderr else 'No detailed error message'}")
        print(f"📁 The processed clips are still in: {temp_dir}")
