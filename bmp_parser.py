import struct
from dataclasses import dataclass
from typing import List, Tuple, Optional
import math

@dataclass
class BMPFileHeader:
    """BMP File Header structure."""
    type: bytes  # Should be b'BM' (2 bytes)
    size: int    # Total file size (4 bytes)
    reserved1: int  # Reserved (2 bytes)
    reserved2: int  # Reserved (2 bytes)
    offset: int  # Offset to pixel data (4 bytes)

@dataclass
class BMPInfoHeader:
    """BMP Info Header structure (BITMAPINFOHEADER)."""
    header_size: int  # Size of this header (e.g., 40) (4 bytes)
    width: int  # Image width in pixels (4 bytes)
    height: int  # Image height in pixels (can be negative for top-down) (4 bytes)
    planes: int  # Number of color planes (must be 1) (2 bytes)
    bits_per_pixel: int  # Color depth (1, 4, 8, 16, 24, 32) (2 bytes)
    compression: int  # Compression method (0 for BI_RGB - uncompressed) (4 bytes)
    image_size: int  # Size of raw bitmap data (can be 0 for BI_RGB) (4 bytes)
    x_pixels_per_meter: int  # Horizontal resolution (4 bytes)
    y_pixels_per_meter: int  # Vertical resolution (4 bytes)
    colors_used: int  # Number of colors in palette (0 means 2^bits_per_pixel) (4 bytes)
    important_colors: int  # Number of important colors (0 means all) (4 bytes)

@dataclass
class BMPImage:
    """Represents a parsed BMP image."""
    file_header: BMPFileHeader
    info_header: BMPInfoHeader
    color_palette: Optional[List[Tuple[int, int, int, int]]]  # List of (B, G, R, A) tuples
    pixel_data: List[List[int]]  # 2D list of palette indices


def parse_bmp_file_header(file_bytes: bytes) -> BMPFileHeader:
    """
    Parses the 14-byte BMP file header.
    """
    if len(file_bytes) < 14:
        raise ValueError("File header bytes are less than 14 bytes.")

    type_val, size, reserved1, reserved2, offset = struct.unpack('<2sIHHI', file_bytes[:14])

    if type_val != b'BM':
        raise ValueError(f"Invalid BMP signature: {type_val}. Expected b'BM'.")

    return BMPFileHeader(
        type=type_val,
        size=size,
        reserved1=reserved1,
        reserved2=reserved2,
        offset=offset
    )

def parse_bmp_info_header(file_bytes: bytes) -> BMPInfoHeader:
    """
    Parses the BMP info header (assumes BITMAPINFOHEADER - 40 bytes).
    """
    if len(file_bytes) < 40:
        raise ValueError("Info header bytes are less than 40 bytes for BITMAPINFOHEADER.")

    # BITMAPINFOHEADER is 40 bytes
    # <IiiHHIIiiII
    # I: header_size (unsigned int)
    # i: width (signed int)
    # i: height (signed int)
    # H: planes (unsigned short)
    # H: bits_per_pixel (unsigned short)
    # I: compression (unsigned int)
    # I: image_size (unsigned int)
    # i: x_pixels_per_meter (signed int)
    # i: y_pixels_per_meter (signed int)
    # I: colors_used (unsigned int)
    # I: important_colors (unsigned int)
    header_size, width, height, planes, bits_per_pixel, \
    compression, image_size, x_pixels_per_meter, y_pixels_per_meter, \
    colors_used, important_colors = struct.unpack('<IiiHHIIiiII', file_bytes[:40])

    return BMPInfoHeader(
        header_size=header_size,
        width=width,
        height=height,
        planes=planes,
        bits_per_pixel=bits_per_pixel,
        compression=compression,
        image_size=image_size,
        x_pixels_per_meter=x_pixels_per_meter,
        y_pixels_per_meter=y_pixels_per_meter,
        colors_used=colors_used,
        important_colors=important_colors
    )

# Placeholder for remaining functions
def read_color_palette(file, info_header: BMPInfoHeader) -> Optional[List[Tuple[int, int, int, int]]]:
    """
    Reads the color palette from the BMP file.
    Should only be called for indexed images (bits_per_pixel <= 8).
    Each color entry is 4 bytes (B, G, R, A - alpha/reserved is often 0).
    """
    if not (info_header.bits_per_pixel <= 8):
        # This function should not be called for non-indexed images,
        # but if it is, return None as there's no palette to read.
        return None

    if info_header.colors_used == 0:
        num_entries = 1 << info_header.bits_per_pixel  # 2^bits_per_pixel
    else:
        num_entries = info_header.colors_used

    palette: List[Tuple[int, int, int, int]] = []

    # Each color entry is 4 bytes: B, G, R, A (or reserved)
    # The file pointer should be correctly positioned before calling this function.
    # Typically, the color palette immediately follows the DIB header.
    for _ in range(num_entries):
        try:
            entry_bytes = file.read(4)
            if len(entry_bytes) < 4:
                # This might happen if the file is truncated or colors_used is incorrect
                # For robustness, we can stop reading or raise an error.
                # Here, we'll log a warning or just stop, returning what we have.
                # print(f"Warning: Could not read full color entry. Expected 4 bytes, got {len(entry_bytes)}.")
                break
            b, g, r, a = struct.unpack('<BBBB', entry_bytes)
            palette.append((b, g, r, a))
        except struct.error:
            # Handle cases where unpacking might fail, though less likely with fixed read size
            # print("Error unpacking color entry.")
            break # Or raise an error

    return palette

def read_pixel_data(file, file_header: BMPFileHeader, info_header: BMPInfoHeader) -> List[List[int]]:
    """
    Reads the pixel data from the BMP file.
    Handles 1-bit, 4-bit, and 8-bit indexed images.
    Pixel data is read row by row, and padding is handled.
    If info_header.height is positive, rows are read bottom-up and then reversed.
    """
    file.seek(file_header.offset)

    # Calculate row stride in bytes (must be a multiple of 4)
    # Each row is padded to a multiple of 4 bytes.
    bits_per_row = info_header.width * info_header.bits_per_pixel
    row_stride_bytes = math.ceil(bits_per_row / 32) * 4
    # Alternative calculation: ((info_header.width * info_header.bits_per_pixel + 31) // 32) * 4

    pixel_rows: List[List[int]] = []
    num_rows_to_read = abs(info_header.height)

    for _ in range(num_rows_to_read):
        row_data = file.read(row_stride_bytes)
        if not row_data:
            # Should not happen in a valid BMP if image_size is correct
            # print("Warning: Could not read expected row data; file may be truncated.")
            break

        current_row_pixels: List[int] = []

        if info_header.bits_per_pixel == 8:
            # 8-bit: 1 byte per pixel
            for i in range(info_header.width):
                if i < len(row_data):
                    current_row_pixels.append(row_data[i])
                else:
                    # Should not happen if row_stride_bytes and width are correct
                    # print("Warning: Not enough data in row for 8-bit pixels.")
                    break
        elif info_header.bits_per_pixel == 4:
            # 4-bit: 2 pixels per byte
            pixels_processed = 0
            for byte_index in range(math.ceil(info_header.width / 2)):
                if byte_index < len(row_data):
                    byte = row_data[byte_index]
                    # First pixel is in the high nibble
                    if pixels_processed < info_header.width:
                        current_row_pixels.append((byte >> 4) & 0x0F)
                        pixels_processed += 1
                    # Second pixel is in the low nibble
                    if pixels_processed < info_header.width:
                        current_row_pixels.append(byte & 0x0F)
                        pixels_processed += 1
                else:
                    # print("Warning: Not enough data in row for 4-bit pixels.")
                    break
        elif info_header.bits_per_pixel == 1:
            # 1-bit: 8 pixels per byte
            pixels_processed = 0
            for byte_index in range(math.ceil(info_header.width / 8)):
                if byte_index < len(row_data):
                    byte = row_data[byte_index]
                    for bit_pos in range(8):
                        if pixels_processed < info_header.width:
                            # Pixels are stored from MSB to LSB within a byte
                            pixel_value = (byte >> (7 - bit_pos)) & 0x01
                            current_row_pixels.append(pixel_value)
                            pixels_processed += 1
                        else:
                            break # Processed all pixels for this row
                else:
                    # print("Warning: Not enough data in row for 1-bit pixels.")
                    break
        else:
            # This case should be caught by load_bmp validation, but as a safeguard:
            raise NotImplementedError(
                f"Unsupported bits_per_pixel: {info_header.bits_per_pixel} in read_pixel_data"
            )

        pixel_rows.append(current_row_pixels)

    # If height is positive, the BMP is stored bottom-up. We need to reverse the rows.
    if info_header.height > 0:
        pixel_rows.reverse()

    return pixel_rows

def load_bmp(filepath: str) -> BMPImage:
    """
    Loads a BMP file, parses its headers, color palette (if any), and pixel data.
    Performs basic validation for supported BMP types.
    """
    try:
        with open(filepath, 'rb') as f:
            # 1. Read and parse the file header (14 bytes)
            file_header_bytes = f.read(14)
            if len(file_header_bytes) < 14:
                raise ValueError(f"Could not read 14 bytes for BMP file header from '{filepath}'.")
            file_header = parse_bmp_file_header(file_header_bytes)

            # Initial validation (already done in parse_bmp_file_header, but can be re-checked)
            if file_header.type != b'BM':
                raise ValueError(f"Not a BMP file. Signature is {file_header.type}")

            # 2. Read and parse the info header
            # The DIB header size is given by the first 4 bytes of the DIB header itself.
            # We read these first 4 bytes to know the DIB header size.
            dib_header_size_bytes = f.read(4)
            if len(dib_header_size_bytes) < 4:
                raise ValueError("Could not read DIB header size.")

            dib_header_size = struct.unpack('<I', dib_header_size_bytes)[0]

            # We assume BITMAPINFOHEADER (40 bytes) as the most common one for basic BMPs.
            # Other types exist (BITMAPCOREHEADER, BITMAPV4HEADER, BITMAPV5HEADER)
            # but this parser focuses on BITMAPINFOHEADER.
            # We read the rest of the BITMAPINFOHEADER (36 bytes as we already read 4).
            # The file pointer is currently right after the DIB header size.

            info_header_bytes_remaining = f.read(dib_header_size - 4)
            if len(info_header_bytes_remaining) < (dib_header_size - 4):
                raise ValueError(f"Could not read {dib_header_size - 4} bytes for DIB header.")

            full_info_header_bytes = dib_header_size_bytes + info_header_bytes_remaining

            # For this implementation, we are strictly expecting BITMAPINFOHEADER (40 bytes)
            if dib_header_size != 40:
                raise NotImplementedError(
                    f"Unsupported DIB header size: {dib_header_size}. Only BITMAPINFOHEADER (40 bytes) is supported."
                )

            info_header = parse_bmp_info_header(full_info_header_bytes)

            # 3. Validations
            if info_header.compression != 0:
                raise NotImplementedError("Compressed BMPs are not supported.")

            supported_bpp = [1, 4, 8]
            if info_header.bits_per_pixel not in supported_bpp:
                raise NotImplementedError(
                    f"Only {', '.join(map(str, supported_bpp))}-bit indexed BMPs are supported. "
                    f"Got {info_header.bits_per_pixel}-bit."
                )

            if info_header.planes != 1:
                # This is a strict requirement for BMPs
                raise ValueError(f"Number of color planes must be 1. Got {info_header.planes}.")

            # 4. Read color palette (if applicable)
            color_palette: Optional[List[Tuple[int, int, int, int]]] = None
            if info_header.bits_per_pixel <= 8:
                # The file pointer should be immediately after the DIB header.
                # parse_bmp_info_header consumed the DIB header bytes.
                color_palette = read_color_palette(f, info_header)
                if color_palette is None and info_header.colors_used != 0 : # if colors_used is 0, it's 2^bpp
                     # This might indicate an issue if a palette was expected
                     pass # Or raise error/warning

            # 5. Read pixel data
            # The read_pixel_data function will seek to file_header.offset internally.
            pixel_data = read_pixel_data(f, file_header, info_header)

            return BMPImage(
                file_header=file_header,
                info_header=info_header,
                color_palette=color_palette,
                pixel_data=pixel_data
            )

    except FileNotFoundError:
        raise FileNotFoundError(f"Error: BMP file not found at '{filepath}'.")
    except ValueError as ve: # Catch parsing errors
        raise ValueError(f"Error parsing BMP file '{filepath}': {ve}")
    except NotImplementedError as nie: # Catch unsupported features
        raise NotImplementedError(f"Unsupported BMP feature in '{filepath}': {nie}")
    except Exception as e: # Catch any other unexpected errors
        raise Exception(f"An unexpected error occurred while loading '{filepath}': {e}")
