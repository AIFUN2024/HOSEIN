
import struct
from dataclasses import dataclass
from typing import List, Tuple, Optional
import math
import argparse
import sys


# --- Data Structures ---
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


# --- BMP Parser Functions ---


# --- Image Resizer Functions ---

def resize_nearest_neighbor(
    pixel_data: List[List[int]],
    original_width: int,
    original_height: int,
    new_width: int,
    new_height: int
) -> List[List[int]]:
    """
    Resizes image data using the nearest neighbor algorithm.

    Args:
        pixel_data: A list of lists representing the original image's pixel
                    palette indices (top-to-bottom rows).
        original_width: The width of the original image.
        original_height: The height of the original image.
        new_width: The target width for the resized image.
        new_height: The target height for the resized image.

    Returns:
        A new list of lists representing the resized image's pixel data.
        Returns an empty list if new_width or new_height is zero,
        or if original pixel_data is empty or malformed.
    """

    if new_width <= 0 or new_height <= 0:
        # print("Warning: New width or new height is zero or negative. Returning empty list.")
        return []

    if not pixel_data or original_height == 0 or original_width == 0:
        # print("Warning: Original pixel data is empty or dimensions are zero. Returning empty list.")
        # If new_width/new_height are non-zero, this implies creating an empty image of that size.
        # For consistency with the expectation of resizing *existing* data,
        # if original data is invalid, we return empty.
        # If the intent was to create a new blank image, that's a different function.
        if new_width > 0 and new_height > 0 : # to allow creating empty image if new_width/height are positive
             return [[0 for _ in range(new_width)] for _ in range(new_height)] # or just return []
        return []

    # Verify consistency of pixel_data dimensions
    if len(pixel_data) != original_height or any(len(row) != original_width for row in pixel_data):
        raise ValueError("Original pixel_data dimensions do not match original_width and original_height.")


    # Calculate scale ratios
    # x_scale maps a coordinate in the new image to the corresponding coordinate in the old image
    # y_scale maps a coordinate in the new image to the corresponding coordinate in the old image
    x_scale = original_width / new_width
    y_scale = original_height / new_height

    # Create new pixel matrix, initialized to 0 (or any default palette index)
    new_pixel_data: List[List[int]] = [[0 for _ in range(new_width)] for _ in range(new_height)]

    # Iterate over each pixel in the new (target) image
    for y_new in range(new_height):
        for x_new in range(new_width):
            # Find the corresponding pixel in the original image
            # For nearest neighbor, we take the floor of the scaled coordinate
            source_x = math.floor(x_new * x_scale)
            source_y = math.floor(y_new * y_scale)

            # Clamp coordinates to ensure they are within the bounds of the original image
            # This handles potential floating-point inaccuracies or when scaling up,
            # ensuring we don't try to access an out-of-bounds pixel.
            source_x = min(max(source_x, 0), original_width - 1)
            source_y = min(max(source_y, 0), original_height - 1)

            # Get the palette index from the original pixel data
            # (source_y is row, source_x is column)
            palette_index = pixel_data[source_y][source_x]

            # Assign it to the new pixel data
            new_pixel_data[y_new][x_new] = palette_index

    return new_pixel_data


# --- BMP Writer Functions ---

def pack_pixel_row_1bit(pixel_row_indices: list[int]) -> bytes:
    """
    Packs a list of 0/1 indices for a single row into bytes (8 pixels per byte).
    Returns a bytes object for the packed row (excluding padding).
    """
    packed_bytes = bytearray()
    num_pixels = len(pixel_row_indices)
    for i in range(0, num_pixels, 8):
        byte = 0
        for j in range(8):
            if (i + j) < num_pixels:
                if pixel_row_indices[i + j] == 1:
                    byte |= (1 << (7 - j)) # MSB first
        packed_bytes.append(byte)
    return bytes(packed_bytes)

def pack_pixel_row_4bit(pixel_row_indices: list[int]) -> bytes:
    """
    Packs a list of palette indices (0-15) for a single row into bytes
    (2 pixels per byte, high nibble first for the leftmost pixel of the pair).
    Returns a bytes object for the packed row (excluding padding).
    """
    packed_bytes = bytearray()
    num_pixels = len(pixel_row_indices)
    for i in range(0, num_pixels, 2):
        byte = 0
        # First pixel (leftmost of the pair) goes into the high nibble
        byte = (pixel_row_indices[i] & 0x0F) << 4
        if (i + 1) < num_pixels:
            # Second pixel goes into the low nibble
            byte |= (pixel_row_indices[i+1] & 0x0F)
        packed_bytes.append(byte)
    return bytes(packed_bytes)

def pack_pixel_row_8bit(pixel_row_indices: list[int]) -> bytes:
    """
    Converts a list of palette indices (0-255) for a single row directly to bytes.
    Returns a bytes object for the packed row (excluding padding).
    """
    # Each index is a byte
    return bytes(pixel_row_indices)

def save_bmp(bmp_image: BMPImage, output_filepath: str):
    """
    Saves a BMPImage object to the specified output filepath.
    The bmp_image object is assumed to have its info_header (width, height)
    and pixel_data updated if it was resized.
    """
    if not bmp_image or not bmp_image.info_header or not bmp_image.pixel_data:
        raise ValueError("Invalid BMPImage object provided.")

    # Extract info from BMPImage
    info_header = bmp_image.info_header
    bits_per_pixel = info_header.bits_per_pixel
    width = info_header.width
    # BMP height can be negative (top-down), but for size calculations, use absolute
    height_abs = abs(info_header.height)

    if width == 0 or height_abs == 0:
        raise ValueError("Image width or height cannot be zero.")

    # Calculate actual bytes needed for pixel data in a row (unpadded)
    if bits_per_pixel == 1:
        actual_row_data_bytes = math.ceil(width / 8)
    elif bits_per_pixel == 4:
        actual_row_data_bytes = math.ceil(width / 2)
    elif bits_per_pixel == 8:
        actual_row_data_bytes = width
    else:
        raise NotImplementedError(f"Unsupported bit depth for writing: {bits_per_pixel}-bit")

    # Calculate row stride (padded length of a row in bytes)
    # Each row must be a multiple of 4 bytes.
    row_stride_bytes = ((bits_per_pixel * width + 31) // 32) * 4
    padding_bytes_per_row = row_stride_bytes - actual_row_data_bytes

    pixel_data_size = row_stride_bytes * height_abs

    color_palette_size = 0
    num_palette_entries = 0
    if bits_per_pixel <= 8:
        if info_header.colors_used != 0:
            num_palette_entries = info_header.colors_used
        else:
            # If colors_used is 0, it implies the maximum number of colors for the bit depth
            num_palette_entries = 1 << bits_per_pixel # 2^bits_per_pixel

        # Palette entries are BGRA, 4 bytes each
        color_palette_size = num_palette_entries * 4

        # Ensure the provided palette matches this, or is at least sufficient
        if bmp_image.color_palette is None or len(bmp_image.color_palette) < num_palette_entries:
            # If we auto-calculated num_palette_entries (e.g. 256 for 8bpp)
            # and the provided palette is smaller, this is problematic.
            # However, if colors_used was set, we trust that.
            # For simplicity, we'll write what's given, up to num_palette_entries.
            # A more robust implementation might pad the palette or error here.
            pass


    dib_header_size = info_header.header_size # Should be 40 for BITMAPINFOHEADER
    if dib_header_size != 40:
        # This writer specifically targets BITMAPINFOHEADER
        raise ValueError(f"DIB header size must be 40, got {dib_header_size}")

    file_header_size = 14 # Standard BMP file header size

    pixel_offset = file_header_size + dib_header_size + color_palette_size
    total_file_size = pixel_offset + pixel_data_size

    # Prepare File Header
    # Type (2s), Size (I), Reserved1 (H), Reserved2 (H), Offset (I)
    file_header = BMPFileHeader(
        type=b'BM',
        size=total_file_size,
        reserved1=0,
        reserved2=0,
        offset=pixel_offset
    )

    # Update relevant fields in the info_header instance from bmp_image
    # Width, Height, BitsPerPixel, X/Y PixelsPerMeter should already be set correctly
    # by the process that created/modified this BMPImage object (e.g. a resize function).
    info_header.image_size = pixel_data_size # Size of raw bitmap data
    # info_header.colors_used and info_header.important_colors should also be correctly set.
    # If colors_used was 0, it means 2^bpp, which is fine.

    try:
        with open(output_filepath, 'wb') as f:
            # Write File Header
            f.write(struct.pack('<2sIHHI',
                                file_header.type,
                                file_header.size,
                                file_header.reserved1,
                                file_header.reserved2,
                                file_header.offset))

            # Write DIB Header (BITMAPINFOHEADER)
            # <IiiHHIIiiII
            f.write(struct.pack('<IiiHHIIiiII',
                                info_header.header_size,
                                info_header.width,
                                info_header.height, # This can be negative for top-down
                                info_header.planes,
                                info_header.bits_per_pixel,
                                info_header.compression,
                                info_header.image_size,
                                info_header.x_pixels_per_meter,
                                info_header.y_pixels_per_meter,
                                info_header.colors_used,
                                info_header.important_colors))

            # Write Color Palette
            if bits_per_pixel <= 8:
                if bmp_image.color_palette:
                    for i in range(num_palette_entries):
                        if i < len(bmp_image.color_palette):
                            color = bmp_image.color_palette[i]
                            b, g, r = color[0], color[1], color[2]
                            a = color[3] if len(color) == 4 else 0 # Default alpha to 0 if not provided
                            f.write(struct.pack('<BBBB', b, g, r, a))
                        else:
                            # If palette is shorter than num_palette_entries, write black
                            f.write(struct.pack('<BBBB', 0,0,0,0))
                elif num_palette_entries > 0 :
                    # If no palette provided but entries are expected (e.g. grayscale), write black/zeros
                    # This is a fallback; ideally, a valid palette should always be present for indexed images.
                    for _ in range(num_palette_entries):
                         f.write(struct.pack('<BBBB', 0,0,0,0))


            # Write Pixel Data
            # The file pointer should be at pixel_offset after writing headers and palette.
            # We can do f.seek(pixel_offset) to be absolutely sure,
            # but sequential writes should place it correctly.
            f.seek(file_header.offset)

            # BMP pixel data is stored bottom-up if height is positive,
            # or top-down if height is negative.
            # We assume bmp_image.pixel_data is always visually top-to-bottom.
            rows_to_write = bmp_image.pixel_data
            if info_header.height > 0: # Positive height means BMP stores rows bottom-up
                rows_to_write = reversed(bmp_image.pixel_data)

            # Padding bytes to add at the end of each row
            padding = b'\x00' * padding_bytes_per_row

            for pixel_row_indices in rows_to_write:
                if len(pixel_row_indices) != width:
                    raise ValueError(
                        f"Pixel row length {len(pixel_row_indices)} does not match image width {width}."
                    )

                packed_row_data: bytes
                if bits_per_pixel == 1:
                    packed_row_data = pack_pixel_row_1bit(pixel_row_indices)
                elif bits_per_pixel == 4:
                    packed_row_data = pack_pixel_row_4bit(pixel_row_indices)
                elif bits_per_pixel == 8:
                    packed_row_data = pack_pixel_row_8bit(pixel_row_indices)
                else:
                    # This should have been caught earlier, but as a safeguard:
                    raise NotImplementedError(f"Unsupported bit depth for writing pixel data: {bits_per_pixel}")

                if len(packed_row_data) != actual_row_data_bytes:
                     raise ValueError(
                        f"Packed row data size {len(packed_row_data)} does not match "
                        f"expected actual_row_data_bytes {actual_row_data_bytes} for {bits_per_pixel}bpp."
                    )

                f.write(packed_row_data)
                f.write(padding)

    except IOError as e:
        raise IOError(f"Error writing BMP file to '{output_filepath}': {e}")
    except Exception as e:
        # Catch any other unexpected errors during writing
        raise Exception(f"An unexpected error occurred while saving BMP to '{output_filepath}': {e}")


# --- Main Application Logic ---

def main_entry_point():
    """
    Main function to handle argument parsing, BMP loading, resizing, and saving.
    """
    parser = argparse.ArgumentParser(
        description="Resize BMP images using Nearest Neighbor algorithm. "
                    "Supports 1-bit, 4-bit, and 8-bit uncompressed indexed BMP files."
    )
    parser.add_argument("input_file", help="Path to the input BMP file.")
    parser.add_argument("output_file", help="Path to save the resized BMP file.")
    parser.add_argument("width", type=int, help="Target width for the resized image.")
    parser.add_argument("height", type=int, help="Target height for the resized image.")

    args = parser.parse_args()

    # Input validation for arguments
    if args.width <= 0:
        print("Error: Target width must be a positive integer.", file=sys.stderr)
        sys.exit(1)
    if args.height <= 0:
        print("Error: Target height must be a positive integer.", file=sys.stderr)
        sys.exit(1)

    try:
        # 1. Load BMP
        print(f"Loading BMP file: {args.input_file}...")
        bmp_image = load_bmp(args.input_file)
        print("BMP file loaded successfully.")

        # Display some info about the loaded BMP
        print(f"  Original dimensions: {bmp_image.info_header.width}x{abs(bmp_image.info_header.height)}")
        print(f"  Bit depth: {bmp_image.info_header.bits_per_pixel}-bit")
        if bmp_image.color_palette is not None:
            print(f"  Color palette entries: {len(bmp_image.color_palette)}")

        # The parser already validates for:
        # - b'BM' signature
        # - Compression (must be 0, BI_RGB)
        # - Bits per pixel (must be 1, 4, or 8)
        # - DIB header size (must be 40)

        # 2. Resize Image
        original_width = bmp_image.info_header.width
        # Use absolute height for resizer as pixel_data is always top-to-bottom
        original_height = abs(bmp_image.info_header.height)

        print(f"Resizing image to {args.width}x{args.height} using nearest neighbor...")
        new_pixel_data = resize_nearest_neighbor(
            bmp_image.pixel_data,
            original_width,
            original_height,
            args.width,
            args.height
        )

        if not new_pixel_data:
            # This case should ideally be caught by args.width/height <= 0 check earlier,
            # or if resizer returns empty for other reasons (e.g. original data empty and new dims > 0)
            print("Error: Resizing resulted in empty image data. This might be due to zero target dimensions or empty source.", file=sys.stderr)
            sys.exit(1)
        print("Image resized successfully.")

        # 3. Update BMPImage Object for Writing
        # We will modify a 'copy' of the info_header to avoid altering the original loaded bmp_image's state
        # if we were to use it again. For file_header, save_bmp creates a new one.

        # Create a new info_header object based on the old one
        resized_info_header = BMPInfoHeader(
            header_size=bmp_image.info_header.header_size, # Should be 40
            width=args.width,
            height=args.height, # Store target height as positive (bottom-up convention for writer)
                                # The writer will handle reversing rows if height is positive.
            planes=bmp_image.info_header.planes, # Should be 1
            bits_per_pixel=bmp_image.info_header.bits_per_pixel,
            compression=bmp_image.info_header.compression, # Should be 0
            image_size=0, # Will be recalculated by save_bmp
            x_pixels_per_meter=bmp_image.info_header.x_pixels_per_meter, # Retain original resolution if desired
            y_pixels_per_meter=bmp_image.info_header.y_pixels_per_meter, # Retain original resolution if desired
            colors_used=bmp_image.info_header.colors_used, # Crucial for palette
            important_colors=bmp_image.info_header.important_colors
        )

        # Create the BMPImage object for saving
        # The file_header in this object is a placeholder; save_bmp will construct the correct one.
        resized_bmp_image = BMPImage(
            file_header=bmp_image.file_header, # Placeholder, save_bmp calculates new
            info_header=resized_info_header,
            color_palette=bmp_image.color_palette, # Palette remains the same
            pixel_data=new_pixel_data
        )

        # 4. Save Resized BMP
        print(f"Saving resized BMP to: {args.output_file}...")
        save_bmp(resized_bmp_image, args.output_file)
        print(f"Resized BMP saved successfully to {args.output_file}.")

    except FileNotFoundError:
        print(f"Error: Input file '{args.input_file}' not found.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, NotImplementedError) as e:
        # These can come from bmp_parser for invalid/unsupported BMPs
        # or from bmp_writer for issues during saving prep.
        print(f"Error processing BMP file: {e}", file=sys.stderr)
        sys.exit(1)
    except IOError as e:
        # For file read/write issues not covered by FileNotFoundError
        print(f"File I/O error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        # Catch-all for any other unexpected errors
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        # For debugging, you might want to print the full traceback
        # import traceback
        # traceback.print_exc()
        sys.exit(1)



if __name__ == '__main__':
    main_entry_point() # Call the renamed main function
