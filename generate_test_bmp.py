import struct
import math

# Using functions from bmp_writer and classes from bmp_parser
from bmp_parser import BMPFileHeader, BMPInfoHeader, BMPImage
from bmp_writer import pack_pixel_row_1bit, pack_pixel_row_4bit, pack_pixel_row_8bit

def create_mock_bmp_bytes(filename, width, height, bpp, palette, pixel_indices_top_down):
    """
    Creates the byte content for a mock BMP file.
    pixel_indices_top_down should be provided in visual top-to-bottom order.
    """
    info_header = BMPInfoHeader(
        header_size=40,
        width=width,
        height=height, # Store as positive for bottom-up
        planes=1,
        bits_per_pixel=bpp,
        compression=0,
        image_size=0, # Will be calculated
        x_pixels_per_meter=2835, # Approx 72 DPI
        y_pixels_per_meter=2835, # Approx 72 DPI
        colors_used=len(palette) if palette else 0,
        important_colors=0
    )

    # Calculate actual_row_data_bytes and row_stride_bytes
    if bpp == 1:
        actual_row_data_bytes = math.ceil(width / 8)
    elif bpp == 4:
        actual_row_data_bytes = math.ceil(width / 2)
    elif bpp == 8:
        actual_row_data_bytes = width
    else:
        raise ValueError("Unsupported bpp for mock generation")

    row_stride_bytes = ((bpp * width + 31) // 32) * 4
    padding_bytes_per_row = row_stride_bytes - actual_row_data_bytes
    pixel_data_size = row_stride_bytes * abs(height)
    info_header.image_size = pixel_data_size

    color_palette_size = 0
    if palette:
        color_palette_size = len(palette) * 4

    file_header_size = 14
    dib_header_size = 40
    pixel_offset = file_header_size + dib_header_size + color_palette_size
    total_file_size = pixel_offset + pixel_data_size

    file_header = BMPFileHeader(
        type=b'BM',
        size=total_file_size,
        reserved1=0,
        reserved2=0,
        offset=pixel_offset
    )

    # --- Start writing bytes ---
    all_bytes = bytearray()

    # File Header
    all_bytes.extend(struct.pack('<2sIHHI', file_header.type, file_header.size,
                                 file_header.reserved1, file_header.reserved2, file_header.offset))

    # DIB Header
    all_bytes.extend(struct.pack('<IiiHHIIiiII', info_header.header_size, info_header.width,
                                 info_header.height, info_header.planes, info_header.bits_per_pixel,
                                 info_header.compression, info_header.image_size,
                                 info_header.x_pixels_per_meter, info_header.y_pixels_per_meter,
                                 info_header.colors_used, info_header.important_colors))

    # Color Palette
    if palette:
        for color in palette:
            b, g, r = color[0], color[1], color[2]
            # The palette in BMP is B,G,R,Reserved (often 0). My parser reads it as A. My writer writes A.
            actual_a = color[3] if len(color) == 4 else 0
            all_bytes.extend(struct.pack('<BBBB', b, g, r, actual_a))

    # Pixel Data (written bottom-up if height is positive)
    rows_to_write = list(reversed(pixel_indices_top_down)) # BMP default is bottom-up

    padding = b'\x00' * padding_bytes_per_row

    for row_indices in rows_to_write:
        packed_row: bytes
        if bpp == 1:
            packed_row = pack_pixel_row_1bit(row_indices)
        elif bpp == 4:
            packed_row = pack_pixel_row_4bit(row_indices)
        elif bpp == 8:
            packed_row = pack_pixel_row_8bit(row_indices)
        else:
            raise ValueError("Unsupported bpp for pixel packing")

        all_bytes.extend(packed_row)
        all_bytes.extend(padding)

    return bytes(all_bytes)


if __name__ == '__main__':
    # Create test_8bit_2x2.bmp
    pixels_8bit_2x2 = [[0,1],[2,3]] # Visual: Row0: [0,1], Row1: [2,3]
    palette_8bit_2x2 = [(0,0,0,0), (255,0,0,0), (0,255,0,0), (0,0,255,0)] # B, G, R, A
    bytes_8bit_2x2 = create_mock_bmp_bytes("test_8bit_2x2.bmp", 2, 2, 8, palette_8bit_2x2, pixels_8bit_2x2)
    with open("test_8bit_2x2.bmp", "wb") as f:
        f.write(bytes_8bit_2x2)
    print(f"test_8bit_2x2.bmp created ({len(bytes_8bit_2x2)} bytes)")

    # Create test_4bit_4x4.bmp
    pixels_4bit_4x4 = [
        [0,1,2,3],
        [4,5,6,7],
        [8,9,10,11],
        [12,13,14,15]
    ]
    palette_4bit_4x4 = [(i*16, i*16, i*16, 0) for i in range(16)] # 16 shades of gray
    bytes_4bit_4x4 = create_mock_bmp_bytes("test_4bit_4x4.bmp", 4, 4, 4, palette_4bit_4x4, pixels_4bit_4x4)
    with open("test_4bit_4x4.bmp", "wb") as f:
        f.write(bytes_4bit_4x4)
    print(f"test_4bit_4x4.bmp created ({len(bytes_4bit_4x4)} bytes)")

    # Create test_1bit_8x8.bmp (checkerboard)
    pixels_1bit_8x8 = []
    for r in range(8):
        row = []
        for c in range(8):
            row.append((r+c) % 2)
        pixels_1bit_8x8.append(row)
    palette_1bit_8x8 = [(0,0,0,0), (255,255,255,0)] # Black, White
    bytes_1bit_8x8 = create_mock_bmp_bytes("test_1bit_8x8.bmp", 8, 8, 1, palette_1bit_8x8, pixels_1bit_8x8)
    with open("test_1bit_8x8.bmp", "wb") as f:
        f.write(bytes_1bit_8x8)
    print(f"test_1bit_8x8.bmp created ({len(bytes_1bit_8x8)} bytes)")

    # Create test_24bit.bmp (for Test 8)
    # 24-bit BMPs have no palette. bits_per_pixel = 24.
    # For simplicity, a 1x1 24-bit black pixel
    info_header_24bit = BMPInfoHeader(
        header_size=40, width=1, height=1, planes=1, bits_per_pixel=24, compression=0,
        image_size=0, x_pixels_per_meter=2835, y_pixels_per_meter=2835, colors_used=0, important_colors=0
    )
    # Row stride for 1x1 24bit: ((24*1 + 31)//32)*4 = ((24+31)//32)*4 = (55//32)*4 = 1*4 = 4 bytes
    # Pixel data size = 4 bytes (BGR0 for a 1x1 image, with padding)
    pixel_data_24bit_size = ((24 * 1 + 31) // 32) * 4 * 1
    info_header_24bit.image_size = pixel_data_24bit_size

    file_header_size = 14
    dib_header_size = 40
    pixel_offset_24bit = file_header_size + dib_header_size # No palette
    total_file_size_24bit = pixel_offset_24bit + pixel_data_24bit_size

    file_header_24bit = BMPFileHeader(
        type=b'BM', size=total_file_size_24bit, reserved1=0, reserved2=0, offset=pixel_offset_24bit
    )

    all_bytes_24bit = bytearray()
    all_bytes_24bit.extend(struct.pack('<2sIHHI', file_header_24bit.type, file_header_24bit.size,
                                 file_header_24bit.reserved1, file_header_24bit.reserved2, file_header_24bit.offset))
    all_bytes_24bit.extend(struct.pack('<IiiHHIIiiII', info_header_24bit.header_size, info_header_24bit.width,
                                 info_header_24bit.height, info_header_24bit.planes, info_header_24bit.bits_per_pixel,
                                 info_header_24bit.compression, info_header_24bit.image_size,
                                 info_header_24bit.x_pixels_per_meter, info_header_24bit.y_pixels_per_meter,
                                 info_header_24bit.colors_used, info_header_24bit.important_colors))
    # Pixel data: BGR, then padding. For a black pixel (0,0,0)
    all_bytes_24bit.extend(b'\x00\x00\x00\x00') # B=0, G=0, R=0, Padding=0

    with open("test_24bit.bmp", "wb") as f:
        f.write(all_bytes_24bit)
    print(f"test_24bit.bmp created ({len(all_bytes_24bit)} bytes)")
