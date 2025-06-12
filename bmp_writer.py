import struct
import math
from bmp_parser import BMPFileHeader, BMPInfoHeader, BMPImage # Assuming bmp_parser.py is in the same directory or PYTHONPATH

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
