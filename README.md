# Image to JPG

A Python tool for batch image conversion and compression without opening image editing software or manually downloading files from cloud storage.

Version 1.1.1 | December 23, 2026

## Why I Built This

I teach photography at a college, and dealing with student submissions can be frustrating. Different file formats, different color spaces, enormous TIFF, PSD, and PSB files... I spend way too much time downloading, converting, and resizing images.

For years, I kept reminding my students to follow the submission requirements. I even took points off when they didn't. But that didn't really solve my problem.

So I decided to be lazy and write some Python code with AI.

Just run the script and drag a folder from OneDrive, Google Drive, or your computer into Terminal. It automatically converts and compresses images into JPGs and saves them in a new folder called `JPG_AUTO` inside the original folder.

The exported JPGs have a maximum long edge of 3,000 pixels, use the sRGB color space, and are often around 1 MB each. They're still sharp and more than good enough for archiving student work, presentations, websites, and everyday digital use.

No manual downloading, no re-uploading, and no need to open Photoshop, Lightroom, Capture One, or any other image editing software. The original files remain untouched.

For RAW files, I use RawTherapee as the rendering engine. I ran quite a few tests and compared the results with my Photoshop exports. The color and sharpness were surprisingly close.

It's not perfect, but it works. I'd rather spend my time teaching photography, making new work, exploring new media, and spending time with my family than sitting in front of a computer downloading and converting images.

One known issue: CMYK images are not currently supported. I'll fix this after Christmas!

I'm sharing it here for free. If you teach photography or work with a lot of images, feel free to give it a try.

Let me know what you think!

## Output Settings

| Setting | Value |
| --- | --- |
| File format | JPG |
| Maximum long edge | 3000 pixels |
| Color space | sRGB |
| ICC profile | Embedded |
| JPEG quality | 85 |
| Bit depth | 8-bit |
| Resolution metadata | 300 PPI |
| Chroma subsampling | 4:4:4 |
| Output folder | JPG_AUTO |

- Smaller images are not enlarged.
- Original filenames are preserved.
- EXIF, IPTC, and XMP metadata are preserved where supported.
- Subfolders are processed automatically.
- Lens correction is applied to RAW files when suitable profiles are available.
- Existing output files are not overwritten.
- Original files are never modified or deleted.

## Supported Formats

Standard image formats:

- JPG / JPEG
- TIFF
- PSD / PSB
- PNG
- BMP
- WebP

Camera RAW formats include:

- Canon CR2 / CR3
- Nikon NEF / NRW
- Sony ARW
- Fujifilm RAF
- Panasonic RW2
- Olympus ORF
- Pentax PEF
- Sigma X3F
- Hasselblad 3FR
- Phase One IIQ

RAW compatibility depends on the installed version of RawTherapee and camera support.

DNG files are intentionally excluded.

## Installation

The current version was developed and tested on an Apple Silicon Mac running Python 3.13.

Download `image_to_jpg.py` from this repository.

Required software:

- Python 3.13
- RawTherapee
- ExifTool

Open Terminal and navigate to the folder containing the Python script.

Create a virtual environment:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

Install the core Python dependencies:

```bash
python -m pip install numpy Pillow psd-tools
```

Optional image formats and lens correction may require additional components.

## How to Use

Open Terminal, activate your virtual environment, and run:

```bash
python image_to_jpg.py
```

1. Drag a folder from OneDrive, Google Drive, or your computer into Terminal.
2. Press Return.
3. Enter `y` to start the conversion.

That's it.

The converted JPGs will appear in `JPG_AUTO` folders within the original folder structure.

Cloud storage folders must be accessible through your computer's file system. Cloud-only files may be downloaded automatically during processing.

## Known Limitations

- RAW rendering may differ from Adobe Camera Raw.
- Complex PSD and PSB files may not convert correctly.
- Lens correction depends on available lens profiles.
- Not all listed file formats and camera models have been individually tested.
- Windows and Linux compatibility has not been fully tested.

The program does not delete original files. Always review the converted JPGs before removing or archiving anything.

## Feedback

Questions, suggestions, and bug reports are welcome through GitHub Issues.

## Author

**Yiyun Chen**

Photographer and Educator

[yiyunchen.com](https://yiyunchen.com)

Copyright (c) 2026 Yiyun Chen.
