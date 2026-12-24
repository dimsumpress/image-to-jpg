"""
Image to JPG

Author: Yiyun Chen
Website: https://yiyunchen.com/
Version: 1.1.1
Created: 2026-12-23

Description:
    Independent batch image conversion and optimization
    for photography, portfolios, websites, and archives.

Output Specifications:
    JPEG | sRGB | Embedded ICC Profile
    3000 px | Quality 85 | 8-bit | 300 PPI | 4:4:4

Features:
    - RawTherapee RAW rendering
    - DNG files excluded from conversion
    - Auto-Matched Curve processing
    - Dynamic Adobe LCP discovery
    - Automatic RAW lens correction
    - Lensfun fallback
    - EXIF, IPTC, and XMP preservation
    - Recursive folder processing
    - Original filename preservation
    - Original file preservation
    - No image upscaling
    - No file overwriting

Copyright (c) 2026 Yiyun Chen.
"""

import io
import os
import re
import sys
import json
import shlex
import shutil
import tempfile
import subprocess
import unicodedata
import xml.etree.ElementTree as ET

from pathlib import Path
from collections import Counter

import numpy as np

from PIL import Image, ImageCms, ImageOps
from psd_tools import PSDImage
from psd_tools.constants import Resource


# ============================================================
# USER SETTINGS
# ============================================================

VERSION = "1.1.1"

MAX_LONG_EDGE = 3000
JPEG_QUALITY = 85
JPEG_SUBSAMPLING = 0
OUTPUT_DPI = 300

OUTPUT_FOLDER_NAME = "JPG_AUTO"

RAW_PROFILE_NAME = "Auto-Matched Curve - ISO Low"

ENABLE_ADOBE_LCP = True
ENABLE_LENSFUN = True

ENABLE_DISTORTION = True
ENABLE_VIGNETTING = True
ENABLE_CHROMATIC_ABERRATION = False

RAWTHERAPEE_PATH = None
RAWTHERAPEE_PROFILE_PATH = None
EXIFTOOL_PATH = None

CUSTOM_LCP_FOLDERS = []


# ============================================================
# SUPPORTED FORMATS
# ============================================================

RAW_EXTENSIONS = {
    ".3fr", ".arw", ".cr2", ".cr3", ".crw",
    ".dcr", ".erf", ".fff", ".iiq",
    ".kdc", ".mef", ".mos", ".mrw", ".nef",
    ".nrw", ".orf", ".pef", ".raf", ".raw",
    ".rw2", ".rwl", ".sr2", ".srf", ".srw",
    ".x3f",
}

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".jpe",
    ".tif", ".tiff", ".png",
    ".bmp", ".webp", ".psd", ".psb",
}

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    IMAGE_EXTENSIONS.update({".heic", ".heif"})

except ImportError:
    pass

SUPPORTED_EXTENSIONS = RAW_EXTENSIONS | IMAGE_EXTENSIONS

EXCLUDED_FOLDERS = {
    "jpg",
    "jpg_auto",
    "jpg_srgb",
    "jpg_adobergb",
    "raw_test_srgb",
    "lens_correction_test",
    "__pycache__",
    ".git",
}


# ============================================================
# COLOR PROFILE
# ============================================================

SRGB_PROFILE = ImageCms.ImageCmsProfile(
    ImageCms.createProfile("sRGB")
)

SRGB_ICC = SRGB_PROFILE.tobytes()


# ============================================================
# GENERAL UTILITIES
# ============================================================

def normalize_name(value):

    return "".join(
        character.lower()
        for character in str(value or "")
        if character.isalnum()
    )


def filename_key(value):

    return unicodedata.normalize(
        "NFC", str(value)
    ).casefold()


def numeric(value):

    try:
        return float(value)

    except (ValueError, TypeError):
        return None


def manufacturer(value):

    name = normalize_name(value)

    brands = [
        "canon",
        "nikon",
        "sony",
        "fujifilm",
        "panasonic",
        "olympus",
        "omsystem",
        "hasselblad",
        "pentax",
        "ricoh",
        "leica",
        "sigma",
        "phaseone",
        "apple",
    ]

    for brand in brands:

        if name.startswith(brand):
            return brand

    return name


def lens_key(value, camera_make):

    name = normalize_name(value)
    brand = manufacturer(camera_make)

    if brand and name.startswith(brand):
        name = name[len(brand):]

    return name


# ============================================================
# FIND EXTERNAL EXECUTABLES
# ============================================================

def find_executable(name, custom_path, candidates):

    if custom_path:

        path = Path(custom_path).expanduser()

        if path.is_file():
            return str(path)

        raise FileNotFoundError(
            f"Configured executable not found: {path}"
        )

    executable = shutil.which(name)

    if executable:
        return executable

    for candidate in candidates:

        path = Path(candidate).expanduser()

        if path.is_file():
            return str(path)

    raise FileNotFoundError(
        f"Required executable not found: {name}"
    )


def find_rawtherapee():

    candidates = [
        "/opt/homebrew/bin/rawtherapee-cli",
        "/usr/local/bin/rawtherapee-cli",
        "/usr/bin/rawtherapee-cli",
        "/Applications/RawTherapee.app/Contents/MacOS/rawtherapee-cli",
    ]

    if os.name == "nt":

        for variable in (
            "ProgramFiles",
            "ProgramFiles(x86)",
            "LOCALAPPDATA",
        ):

            value = os.environ.get(variable)

            if not value:
                continue

            for folder in Path(value).glob("RawTherapee*"):

                if folder.is_dir():

                    candidates.extend(
                        folder.rglob("rawtherapee-cli.exe")
                    )

    return find_executable(
        "rawtherapee-cli",
        RAWTHERAPEE_PATH,
        candidates,
    )


def find_exiftool():

    return find_executable(
        "exiftool",
        EXIFTOOL_PATH,
        [
            "/opt/homebrew/bin/exiftool",
            "/usr/local/bin/exiftool",
            "/usr/bin/exiftool",
            r"C:\Windows\exiftool.exe",
            r"C:\ExifTool\exiftool.exe",
        ],
    )


# ============================================================
# RAWTHERAPEE PROFILE DISCOVERY
# ============================================================

def find_raw_profile(rawtherapee):

    if RAWTHERAPEE_PROFILE_PATH:

        profile = Path(
            RAWTHERAPEE_PROFILE_PATH
        ).expanduser()

        if profile.is_file():
            return profile

        raise FileNotFoundError(
            f"RAW profile not found: {profile}"
        )

    executable_folder = Path(
        rawtherapee
    ).resolve().parent

    folders = [
        Path(
            "/Applications/RawTherapee.app/"
            "Contents/Resources/share/profiles"
        ),

        Path("/opt/homebrew/share/rawtherapee/profiles"),
        Path("/usr/local/share/rawtherapee/profiles"),
        Path("/usr/share/rawtherapee/profiles"),

        executable_folder / "profiles",
        executable_folder / "share" / "profiles",

        executable_folder.parent / "profiles",
        executable_folder.parent / "share" / "profiles",

        executable_folder.parent
        / "share" / "rawtherapee" / "profiles",
    ]

    expected = normalize_name(RAW_PROFILE_NAME)

    for folder in folders:

        if not folder.is_dir():
            continue

        for profile in folder.rglob("*.pp3"):

            if normalize_name(profile.stem) == expected:
                return profile

    raise FileNotFoundError(
        f"RAW profile not found: {RAW_PROFILE_NAME}"
    )


# ============================================================
# ADOBE LCP DATABASE DISCOVERY
# ============================================================

def find_adobe_folders():

    folders = [
        Path(
            "/Library/Application Support/Adobe/"
            "CameraRaw/LensProfiles"
        ),

        Path.home()
        / "Library/Application Support/Adobe/"
        "CameraRaw/LensProfiles",
    ]

    for variable in (
        "ProgramData",
        "APPDATA",
        "LOCALAPPDATA",
    ):

        value = os.environ.get(variable)

        if value:

            folders.append(
                Path(value)
                / "Adobe"
                / "CameraRaw"
                / "LensProfiles"
            )

    for folder in CUSTOM_LCP_FOLDERS:

        folders.append(
            Path(folder).expanduser()
        )

    return [
        folder for folder in folders
        if folder.is_dir()
    ]


def collect_lcp_files():

    if not ENABLE_ADOBE_LCP:
        return []

    profiles = {}

    for folder in find_adobe_folders():

        try:

            for profile in folder.rglob("*"):

                if (
                    profile.is_file()
                    and profile.suffix.lower() == ".lcp"
                ):

                    profiles[
                        str(profile.resolve())
                    ] = profile

        except OSError as error:

            print(f"LCP warning: {error}")

    return sorted(
        profiles.values(),
        key=lambda path: str(path).casefold(),
    )


# ============================================================
# READ LCP XML
# ============================================================

def read_lcp_metadata(path):

    root = ET.parse(path).getroot()

    fields = {}

    def add_field(name, value):

        name = name.rsplit("}", 1)[-1]
        name = name.rsplit(":", 1)[-1]

        value = str(value or "").strip()

        if value:

            fields.setdefault(
                name, set()
            ).add(value)

    for element in root.iter():

        if element.text:

            add_field(
                element.tag,
                element.text,
            )

        for name, value in element.attrib.items():

            add_field(name, value)

    return fields


# ============================================================
# READ IMAGE METADATA
# ============================================================

def read_metadata(source, exiftool):

    command = [
        exiftool,
        "-j",
        "-n",
        "-a",
        "-G1",

        "-Make",
        "-Model",
        "-LensMake",
        "-LensModel",
        "-FocalLength",
        "-FocalLengthIn35mmFormat",
        "-ScaleFactor35efl",

        "-FileType",
        "-PhotometricInterpretation",
        "-CFARepeatPatternDim",
        "-OpcodeList1",
        "-OpcodeList2",
        "-OpcodeList3",

        str(source),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
    )

    records = json.loads(result.stdout)

    if not records:

        raise RuntimeError(
            "Metadata could not be read."
        )

    return records[0]


def metadata_values(metadata, tag):

    return [
        value
        for key, value in metadata.items()
        if key.rsplit(":", 1)[-1] == tag
        and value not in (None, "")
    ]


def metadata_value(metadata, tag, default=None):

    for group in (
        "ExifIFD",
        "IFD0",
        "Canon",
        "Nikon",
        "Sony",
        "Composite",
    ):

        value = metadata.get(
            f"{group}:{tag}"
        )

        if value not in (None, ""):
            return value

    values = metadata_values(
        metadata,
        tag,
    )

    return values[0] if values else default


# ============================================================
# CLASSIFY RAW AND RENDERED IMAGES
# ============================================================

def classify_image(source, metadata):

    extension = source.suffix.lower()

    photometric = {
        numeric(value)
        for value in metadata_values(
            metadata,
            "PhotometricInterpretation",
        )
    }

    has_cfa = (
        32803 in photometric
        or bool(
            metadata_values(
                metadata,
                "CFARepeatPatternDim",
            )
        )
    )

    is_linear_raw = (
        34892 in photometric
    )

    has_opcodes = any(
        metadata_values(metadata, tag)
        for tag in (
            "OpcodeList1",
            "OpcodeList2",
            "OpcodeList3",
        )
    )

    # TIFF: distinguish ordinary TIFF and RAW TIFF.

    if extension in {".tif", ".tiff"}:

        if has_cfa and not is_linear_raw:
            return "raw", not has_opcodes

        if is_linear_raw:
            return "raw", False

        return "rendered", False

    if extension in RAW_EXTENSIONS:

        return "raw", True

    return "rendered", False


# ============================================================
# SENSOR CROP FACTOR
# ============================================================

def get_crop_factor(metadata):

    crop = numeric(
        metadata_value(
            metadata,
            "ScaleFactor35efl",
        )
    )

    if crop and crop > 0:
        return crop

    focal = numeric(
        metadata_value(
            metadata,
            "FocalLength",
        )
    )

    focal35 = numeric(
        metadata_value(
            metadata,
            "FocalLengthIn35mmFormat",
        )
    )

    if focal and focal35 and focal > 0:
        return focal35 / focal

    return None


# ============================================================
# AUTOMATIC ADOBE LCP MATCHING
# ============================================================

def find_matching_lcp(metadata, lcp_files):

    camera_make = metadata_value(
        metadata, "Make", ""
    )

    camera_model = metadata_value(
        metadata, "Model", ""
    )

    lens_model = metadata_value(
        metadata, "LensModel", ""
    )

    brand = manufacturer(camera_make)

    expected_lens = lens_key(
        lens_model,
        camera_make,
    )

    expected_camera = normalize_name(camera_model)

    crop_factor = get_crop_factor(metadata)

    if not brand or not expected_lens:
        return None

    candidates = []

    for path in lcp_files:

        filename = normalize_name(path.stem)

        if expected_lens not in filename:
            continue

        try:

            fields = read_lcp_metadata(path)

        except (OSError, ET.ParseError):
            continue

        raw_flags = {
            value.lower()
            for value in fields.get(
                "CameraRawProfile", set()
            )
        }

        if raw_flags:

            if not raw_flags.issubset(
                {"true", "1"}
            ):
                continue

        elif not filename.endswith("raw"):
            continue

        profile_lenses = (
            fields.get("LensPrettyName", set())
            | fields.get("Lens", set())
        )

        profile_lenses |= set(
            re.findall(
                r"\(([^()]*)\)",
                path.stem,
            )
        )

        exact_names = {
            lens_key(name, camera_make)
            for name in profile_lenses
        }

        if expected_lens not in exact_names:
            continue

        camera_names = (
            fields.get("Make", set())
            | fields.get("CameraPrettyName", set())
        )

        camera_names.add(
            path.stem.split("(", 1)[0]
        )

        profile_brands = {
            manufacturer(name)
            for name in camera_names
        }

        if brand not in profile_brands:
            continue

        profile_models = (
            fields.get("Model", set())
            | fields.get("CameraPrettyName", set())
        )

        exact_camera = expected_camera in {
            normalize_name(name)
            for name in profile_models
        }

        factors = [
            numeric(value)
            for value in fields.get(
                "SensorFormatFactor", set()
            )
        ]

        factors = [
            value for value in factors
            if value and value > 0
        ]

        sensor_match = False

        if crop_factor and factors:

            sensor_match = any(
                abs(value - crop_factor)
                / crop_factor <= 0.12
                for value in factors
            )

            if not sensor_match:
                continue

        if not exact_camera and not sensor_match:
            continue

        score = (
            100 * int(exact_camera)
            + 20 * int(sensor_match)
        )

        candidates.append(
            (score, path)
        )

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    if (
        len(candidates) > 1
        and candidates[0][0] == candidates[1][0]
    ):

        print(
            "  Ambiguous Adobe LCP match."
        )

        return None

    return candidates[0][1]


# ============================================================
# CREATE RAW PROCESSING PROFILE
# ============================================================

def create_raw_profile(
    base_profile,
    output_profile,
    mode,
    lcp_path=None,
):

    content = base_profile.read_text(
        encoding="utf-8-sig"
    )

    for section in (
        "LensProfile",
        "Distortion",
    ):

        content = re.sub(
            r"(?ms)^\["
            + re.escape(section)
            + r"\][ \t]*\r?\n"
            + r".*?(?=^\[|\Z)",
            "",
            content,
        )

    enabled = mode != "none"

    distortion = str(
        enabled and ENABLE_DISTORTION
    ).lower()

    vignette = str(
        enabled and ENABLE_VIGNETTING
    ).lower()

    chromatic = str(
        enabled and ENABLE_CHROMATIC_ABERRATION
    ).lower()

    lcp_file = (
        str(lcp_path)
        if mode == "lcp" and lcp_path
        else ""
    )

    if os.name == "nt":

        lcp_file = lcp_file.replace(
            "\\", "/"
        )

    settings = f"""

[Distortion]
Amount=0
Auto=false

[LensProfile]
LcMode={mode}
LCPFile={lcp_file}
UseDistortion={distortion}
UseVignette={vignette}
UseCA={chromatic}
"""

    output_profile.write_text(
        content + settings,
        encoding="utf-8",
    )


# ============================================================
# OPEN STANDARD IMAGE
# ============================================================

def open_standard_image(source):

    with Image.open(source) as original:

        if getattr(original, "n_frames", 1) > 1:

            print(
                "  Multi-frame image: using first frame."
            )

            original.seek(0)

        icc_profile = original.info.get(
            "icc_profile"
        )

        exif = original.getexif()

        color_space = exif.get(40961)

        try:

            color_space = exif.get_ifd(
                34665
            ).get(
                40961,
                color_space,
            )

            interop = exif.get_ifd(40965)

            if interop.get(1) in {
                "R03", b"R03"
            }:

                color_space = 2

        except Exception:
            pass

        image = ImageOps.exif_transpose(original)

        image.load()

        return (
            image.copy(),
            icc_profile,
            color_space,
        )


# ============================================================
# OPEN PHOTOSHOP IMAGE
# ============================================================

def open_photoshop_image(source):

    psd = PSDImage.open(source)

    profile = psd.image_resources.get_data(
        Resource.ICC_PROFILE
    )

    image = psd.composite(
        apply_icc=False
    )

    if image is None:

        raise RuntimeError(
            "Photoshop composite could not be rendered."
        )

    image.load()

    return (
        image,
        bytes(profile) if profile else None,
        None,
    )


# ============================================================
# RENDER RAW
# ============================================================

def render_raw_image(
    source,
    temporary_folder,
    rawtherapee,
    raw_profile,
):

    output = temporary_folder / "rendered.tif"

    command = [
        rawtherapee,
        "-o", str(output),
        "-p", str(raw_profile),
        "-t",
        "-b8",
        "-c", str(source),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:

        raise RuntimeError(
            result.stderr.strip()
            or result.stdout.strip()
            or "RAW rendering failed."
        )

    if not output.is_file():

        raise RuntimeError(
            "RawTherapee did not create TIFF."
        )

    image, profile, color_space = (
        open_standard_image(output)
    )

    if not profile:

        raise RuntimeError(
            "RAW output has no embedded ICC profile."
        )

    return image, profile, color_space


# ============================================================
# RAW LENS CORRECTION
# ============================================================

def render_with_lens_correction(
    source,
    temporary_folder,
    rawtherapee,
    base_profile,
    metadata,
    lcp_files,
    allow_correction,
):

    lens = metadata_value(
        metadata,
        "LensModel",
        "Unknown lens",
    )

    print(f"  Lens: {lens}")

    methods = []

    if allow_correction:

        lcp = find_matching_lcp(
            metadata,
            lcp_files,
        )

        if lcp:

            methods.append(
                ("lcp", lcp)
            )

        if (
            ENABLE_LENSFUN
            and lens != "Unknown lens"
        ):

            methods.append(
                ("lfauto", None)
            )

    else:

        print(
            "  External correction disabled "
            "for this RAW type."
        )

    methods.append(
        ("none", None)
    )

    last_error = None

    for index, (mode, lcp) in enumerate(methods):

        folder = (
            temporary_folder / f"attempt_{index}"
        )

        folder.mkdir()

        profile = folder / "render.pp3"

        if mode == "lcp":

            print(
                f"  Adobe LCP: {lcp.name}"
            )

        elif mode == "lfauto":

            print(
                "  Lensfun automatic correction requested."
            )

        else:

            print(
                "  No external lens correction."
            )

        try:

            create_raw_profile(
                base_profile,
                profile,
                mode,
                lcp,
            )

            return render_raw_image(
                source,
                folder,
                rawtherapee,
                profile,
            )

        except Exception as error:

            last_error = error

            print(
                f"  Rendering warning: {error}"
            )

    raise RuntimeError(
        f"RAW rendering failed: {last_error}"
    )


# ============================================================
# SRGB COLOR CONVERSION
# ============================================================

def convert_to_srgb(
    image,
    icc_profile=None,
    color_space=None,
):

    alpha = None

    if image.mode == "P":

        if "transparency" in image.info:

            image = image.convert("RGBA")

        else:

            image = image.convert("RGB")

    if image.mode in {
        "RGBA", "LA", "PA", "RGBa", "La"
    }:

        alpha = image.convert(
            "RGBA"
        ).getchannel("A")

        if image.mode == "LA":

            image = image.getchannel("L")

        else:

            image = image.convert(
                "RGBA"
            ).convert("RGB")

    elif "transparency" in image.info:

        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        image = rgba.convert("RGB")

    elif image.mode == "1":

        image = image.convert("L")

    elif image.mode.startswith("I;16"):

        values = np.asarray(
            image,
            dtype=np.float32,
        )

        values = np.clip(
            np.round(values / 257.0),
            0,
            255,
        ).astype(np.uint8)

        image = Image.fromarray(values)

    if icc_profile:

        profile = ImageCms.ImageCmsProfile(
            io.BytesIO(icc_profile)
        )

        space = (
            profile.profile.xcolor_space
            .strip()
            .upper()
        )

        if space == "RGB":

            image = image.convert("RGB")

        elif space == "GRAY":

            image = image.convert("L")

        elif space == "CMYK":

            if image.mode != "CMYK":

                raise RuntimeError(
                    "CMYK profile mismatch."
                )

        elif space == "LAB":

            if image.mode != "LAB":

                raise RuntimeError(
                    "LAB profile mismatch."
                )

        else:

            raise RuntimeError(
                f"Unsupported ICC space: {space}"
            )

        image = ImageCms.profileToProfile(
            image,
            profile,
            SRGB_PROFILE,
            renderingIntent=1,
            outputMode="RGB",
        )

    else:

        if image.mode in {"CMYK", "LAB"}:

            raise RuntimeError(
                f"Missing ICC profile: {image.mode}"
            )

        if color_space == 2:

            raise RuntimeError(
                "Adobe RGB indicated but ICC missing."
            )

        if image.mode in {"I", "F"}:

            raise RuntimeError(
                "Unsupported high-bit-depth image."
            )

        print(
            "  Untagged image: assuming sRGB."
        )

        image = image.convert("RGB")

    if alpha is not None:

        background = Image.new(
            "RGB",
            image.size,
            (255, 255, 255),
        )

        background.paste(
            image,
            (0, 0),
            alpha,
        )

        image = background

    return image


# ============================================================
# RESIZE AND SAVE JPEG
# ============================================================

def resize_image(image):

    if max(image.size) > MAX_LONG_EDGE:

        image.thumbnail(
            (
                MAX_LONG_EDGE,
                MAX_LONG_EDGE,
            ),
            Image.Resampling.LANCZOS,
        )

    return image


def save_jpeg(image, output):

    image.save(
        output,
        format="JPEG",
        quality=JPEG_QUALITY,
        subsampling=JPEG_SUBSAMPLING,
        optimize=True,
        progressive=False,
        dpi=(OUTPUT_DPI, OUTPUT_DPI),
        icc_profile=SRGB_ICC,
    )


# ============================================================
# METADATA PRESERVATION
# ============================================================

def copy_metadata(
    source,
    output,
    width,
    height,
    exiftool,
    metadata=None,
):

    command = [
        exiftool,

        "-overwrite_original",
        "-TagsFromFile", str(source),

        "-ExifIFD:All",
        "-GPS:All",
        "-IPTC:All",
        "-XMP:All",

        "-IFD0:Make",
        "-IFD0:Model",
        "-IFD0:Artist",
        "-IFD0:Copyright",
        "-IFD0:ImageDescription",
        "-IFD0:ModifyDate",

        "--MakerNotes:All",
        "--ThumbnailImage",
        "--PreviewImage",
        "--JpgFromRaw",
        "--OtherImage",
        "--ICC_Profile:All",

        "--XMP-crs:All",
        "--XMP-xmpMM:All",
        "--XMP-tiff:All",

        "-IFD0:Orientation#=1",

        f"-ExifIFD:ExifImageWidth={width}",
        f"-ExifIFD:ExifImageHeight={height}",
        "-ExifIFD:ColorSpace#=1",

        f"-IFD0:XResolution={OUTPUT_DPI}",
        f"-IFD0:YResolution={OUTPUT_DPI}",
        "-IFD0:ResolutionUnit#=2",

        "-XMP-tiff:Orientation#=1",

        f"-XMP-tiff:ImageWidth={width}",
        f"-XMP-tiff:ImageHeight={height}",

        f"-XMP-exif:ExifImageWidth={width}",
        f"-XMP-exif:ExifImageHeight={height}",
        "-XMP-exif:ColorSpace#=1",

        f"-XMP-tiff:XResolution={OUTPUT_DPI}",
        f"-XMP-tiff:YResolution={OUTPUT_DPI}",
        "-XMP-tiff:ResolutionUnit#=2",

        "-XMP-dc:Format=image/jpeg",
    ]

    if metadata:

        transfers = {
            "Make": "IFD0:Make",
            "Model": "IFD0:Model",
            "LensModel": "ExifIFD:LensModel",
            "LensMake": "ExifIFD:LensMake",
        }

        for source_tag, target_tag in transfers.items():

            value = metadata_value(
                metadata,
                source_tag,
            )

            if value not in (None, ""):

                command.append(
                    f"-{target_tag}={value}"
                )

    command.append(
        str(output)
    )

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:

        raise RuntimeError(
            result.stderr.strip()
            or result.stdout.strip()
            or "Metadata transfer failed."
        )

    if result.stderr.strip():

        print(
            f"  Metadata warning: "
            f"{result.stderr.strip()}"
        )


# ============================================================
# VERIFY OUTPUT
# ============================================================

def verify_output(output, expected_size):

    with Image.open(output) as image:

        image.load()

        if image.format != "JPEG":

            raise RuntimeError(
                "JPEG verification failed."
            )

        if image.mode != "RGB":

            raise RuntimeError(
                "RGB verification failed."
            )

        if image.size != expected_size:

            raise RuntimeError(
                "Incorrect output dimensions."
            )

        if max(image.size) > MAX_LONG_EDGE:

            raise RuntimeError(
                "Maximum dimensions exceeded."
            )

        if image.info.get(
            "icc_profile"
        ) != SRGB_ICC:

            raise RuntimeError(
                "sRGB ICC verification failed."
            )

        if image.getexif().get(274, 1) != 1:

            raise RuntimeError(
                "Incorrect image orientation."
            )


# ============================================================
# OUTPUT FILENAMES
# ============================================================

def get_output_path(source, output_folder):

    if output_folder.is_symlink():

        raise RuntimeError(
            "Unsafe output directory."
        )

    target = output_folder / (
        source.stem + ".jpg"
    )

    if output_folder.exists():

        for existing in output_folder.iterdir():

            if filename_key(
                existing.name
            ) == filename_key(target.name):

                return None

    return target


# ============================================================
# CONVERT SINGLE IMAGE
# ============================================================

def convert_image(
    source,
    output_folder,
    exiftool,
    rawtherapee,
    raw_profile,
    metadata,
    lcp_files,
):

    target = get_output_path(
        source,
        output_folder,
    )

    if target is None:

        print(
            "SKIPPED: Output already exists."
        )

        return "skipped"

    image_type, allow_correction = (
        classify_image(
            source,
            metadata,
        )
    )

    with tempfile.TemporaryDirectory(
        prefix="image_to_jpg_"
    ) as temporary_directory:

        temporary_folder = Path(
            temporary_directory
        )

        temporary_jpeg = (
            temporary_folder / "output.jpg"
        )

        if image_type == "raw":

            image, profile, color_space = (
                render_with_lens_correction(
                    source,
                    temporary_folder,
                    rawtherapee,
                    raw_profile,
                    metadata,
                    lcp_files,
                    allow_correction,
                )
            )

        elif source.suffix.lower() in {
            ".psd", ".psb"
        }:

            print(
                "  Rendered image: no lens correction."
            )

            image, profile, color_space = (
                open_photoshop_image(source)
            )

        else:

            print(
                "  Rendered image: no lens correction."
            )

            image, profile, color_space = (
                open_standard_image(source)
            )

        image = convert_to_srgb(
            image,
            profile,
            color_space,
        )

        image = resize_image(image)

        width, height = image.size

        save_jpeg(
            image,
            temporary_jpeg,
        )

        copy_metadata(
            source,
            temporary_jpeg,
            width,
            height,
            exiftool,
            metadata,
        )

        verify_output(
            temporary_jpeg,
            (width, height),
        )

        output_folder.mkdir(
            parents=True,
            exist_ok=True,
        )

        target = get_output_path(
            source,
            output_folder,
        )

        if target is None:

            return "skipped"

        created = False

        try:

            with target.open("xb") as destination:

                created = True

                with temporary_jpeg.open("rb") as original:

                    shutil.copyfileobj(
                        original,
                        destination,
                    )

        except FileExistsError:

            return "skipped"

        except BaseException:

            if created:

                target.unlink(
                    missing_ok=True
                )

            raise

        print(
            f"CONVERTED: {source.name}"
            f" -> {target.name}"
            f" ({width} x {height})"
        )

        return "converted"


# ============================================================
# COLLECT INPUT FILES
# ============================================================

def excluded_folder(name):

    name = name.casefold()

    return (
        name in EXCLUDED_FOLDERS
        or name.startswith(".")
        or name.endswith("_raw_test")
    )


def collect_files(root):

    files = []

    for current, directories, filenames in os.walk(
        root,
        followlinks=False,
    ):

        folder = Path(current)

        directories[:] = sorted(
            directory
            for directory in directories
            if not excluded_folder(directory)
            and not (
                folder / directory
            ).is_symlink()
        )

        for filename in sorted(filenames):

            if filename.startswith("."):
                continue

            source = folder / filename

            if source.is_symlink():
                continue

            if (
                source.is_file()
                and source.suffix.lower()
                in SUPPORTED_EXTENSIONS
            ):

                files.append(source)

    return files


# ============================================================
# INPUT FOLDER
# ============================================================

def get_input_folder():

    if len(sys.argv) > 1:

        value = sys.argv[1]

    else:

        value = input(
            "\nDrag a folder here:\n"
        ).strip()

    if not value:

        raise ValueError(
            "No folder selected."
        )

    path = Path(value).expanduser()

    if not path.is_dir():

        path = Path(
            value.strip("\"'")
        ).expanduser()

    if not path.is_dir() and os.name != "nt":

        try:

            parts = shlex.split(value)

            if len(parts) == 1:

                path = Path(
                    parts[0]
                ).expanduser()

        except ValueError:

            pass

    if not path.is_dir():

        raise NotADirectoryError(
            f"Invalid folder: {path}"
        )

    path = path.resolve()

    for part in path.parts:

        if (
            part.casefold() in EXCLUDED_FOLDERS
            or part.casefold().endswith("_raw_test")
        ):

            raise ValueError(
                "Please select an original image folder."
            )

    return path


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():

    print()
    print("=" * 60)
    print("IMAGE TO JPG")
    print(f"Version {VERSION}")
    print("Yiyun Chen")
    print("https://yiyunchen.com/")
    print("=" * 60)

    try:

        root = get_input_folder()

        files = collect_files(root)

        if not files:

            print(
                "No supported image files found."
            )

            return 0

        exiftool = find_exiftool()

    except Exception as error:

        print(f"ERROR: {error}")

        return 1

    print()
    print(f"Input folder: {root}")
    print(f"Images found: {len(files)}")
    print(f"Long edge: {MAX_LONG_EDGE} px")
    print(f"JPEG Quality: {JPEG_QUALITY}")
    print("Color space: sRGB")
    print(f"Output: {OUTPUT_FOLDER_NAME}")
    print("Original files and filenames preserved.")

    confirmation = input(
        "\nStart conversion? (y/n): "
    ).strip().lower()

    if confirmation != "y":

        print("Cancelled.")

        return 0

    lcp_files = collect_lcp_files()

    print()

    print(
        f"Adobe LCP files found: {len(lcp_files)}"
    )

    rawtherapee = None
    raw_profile = None

    converted = 0
    skipped = 0
    failed = 0

    destinations = Counter(
        (
            filename_key(source.parent),
            filename_key(source.stem + ".jpg"),
        )
        for source in files
    )

    for index, source in enumerate(
        files, start=1
    ):

        print()
        print("-" * 60)

        print(
            f"[{index}/{len(files)}] "
            f"{source.relative_to(root)}"
        )

        key = (
            filename_key(source.parent),
            filename_key(source.stem + ".jpg"),
        )

        if destinations[key] > 1:

            print(
                "SKIPPED: Original filename conflict."
            )

            skipped += 1

            continue

        output_folder = (
            source.parent / OUTPUT_FOLDER_NAME
        )

        try:

            if get_output_path(
                source,
                output_folder,
            ) is None:

                print(
                    "SKIPPED: Output already exists."
                )

                skipped += 1

                continue

            metadata = read_metadata(
                source,
                exiftool,
            )

            image_type, _ = classify_image(
                source,
                metadata,
            )

            if image_type == "raw":

                if (
                    rawtherapee is None
                    or raw_profile is None
                ):

                    rawtherapee = find_rawtherapee()

                    raw_profile = find_raw_profile(
                        rawtherapee
                    )

                    print(
                        "RAW engine: RawTherapee"
                    )

                    print(
                        f"RAW profile: {raw_profile.stem}"
                    )

            status = convert_image(
                source,
                output_folder,
                exiftool,
                rawtherapee,
                raw_profile,
                metadata,
                lcp_files,
            )

            if status == "converted":

                converted += 1

            elif status == "skipped":

                skipped += 1

        except Exception as error:

            failed += 1

            print(
                f"FAILED: {source.name}"
            )

            print(
                f"Reason: {error}"
            )

    print()
    print("=" * 60)
    print("CONVERSION COMPLETE")
    print("=" * 60)

    print(f"Images found: {len(files)}")
    print(f"Converted:    {converted}")
    print(f"Skipped:      {skipped}")
    print(f"Failed:       {failed}")

    print()
    print("Original files preserved.")
    print("Original filenames preserved.")
    print("=" * 60)

    return 1 if failed else 0


if __name__ == "__main__":

    try:

        sys.exit(main())

    except KeyboardInterrupt:

        print()
        print("Conversion cancelled by user.")

        sys.exit(130)