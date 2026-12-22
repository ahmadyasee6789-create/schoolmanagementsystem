"""Decode the final MP4 and record its actual technical properties."""
from pathlib import Path
import json
import subprocess
import imageio_ffmpeg

out = Path(__file__).resolve().parent
video = out / "schoolix-product-tour.mp4"
reader = imageio_ffmpeg.read_frames(str(video), pix_fmt="rgb24")
metadata = next(reader)
reader.close()
result = subprocess.run(
    [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(video),
     "-map", "0:v:0", "-progress", "pipe:1", "-f", "null", "-"],
    capture_output=True, text=True, check=True,
)
frame_counts = [int(line.split("=", 1)[1]) for line in result.stdout.splitlines() if line.startswith("frame=")]
report = {
    "file": video.name,
    "bytes": video.stat().st_size,
    "width": metadata["size"][0],
    "height": metadata["size"][1],
    "duration_seconds": metadata["duration"],
    "fps": metadata["fps"],
    "codec": metadata["codec"],
    "pixel_format": metadata["pix_fmt"],
    "decoded_frames": frame_counts[-1],
    "decode_errors": result.stderr.strip(),
    "audio": "None (intentional silent edition)",
}
assert report["width"] == 1920 and report["height"] == 1080
assert abs(report["duration_seconds"] - 45) < .05
assert report["fps"] == 30 and report["decoded_frames"] == 1350
assert not report["decode_errors"]
(out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
