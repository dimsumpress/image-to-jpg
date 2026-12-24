# Image to JPG

A Python tool for batch image conversion and compression without opening image editing software or manually downloading files from cloud storage.

Version 1.1.1 | December 23, 2026

## Why I Built This

If you teach photography, you probably know how frustrating it can be to deal with student submissions. Different file formats, different color spaces, and enormous PSD or PSB files. You end up spending hours downloading, converting, and resizing images.

For years, I kept reminding my students to follow the file submission requirements. I even deducted points when they didn't. But that didn't really solve my problem.

So I wrote a program.

Just run the program and drag a folder from OneDrive, Google Drive, or your computer into Terminal. It automatically converts the images into JPGs and saves them in a new folder called `JPG_AUTO` within the original folder.

No manual downloading, no uploading the converted files back to the cloud, and no need to open Photoshop, Lightroom, or any other image editing software.

For RAW files, I use RawTherapee as the rendering engine. I compared the results with my Photoshop exports, and the color and sharpness were surprisingly close.

It's not a perfect program, but it saves me a lot of time. I'd rather spend that time teaching photography or making art.

I'm sharing it here for free. If you teach photography or work with a lot of images, feel free to give it a try.

Let me know what you think.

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
