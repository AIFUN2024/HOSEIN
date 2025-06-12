import argparse
import sys
import math # Though not directly used, good to have if any math ops were needed here
import bmp_parser
import bmp_writer
import image_resizer

def main():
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
        bmp_image = bmp_parser.load_bmp(args.input_file)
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
        new_pixel_data = image_resizer.resize_nearest_neighbor(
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
        resized_info_header = bmp_parser.BMPInfoHeader(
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
        resized_bmp_image = bmp_parser.BMPImage(
            file_header=bmp_image.file_header, # Placeholder, save_bmp calculates new
            info_header=resized_info_header,
            color_palette=bmp_image.color_palette, # Palette remains the same
            pixel_data=new_pixel_data
        )

        # 4. Save Resized BMP
        print(f"Saving resized BMP to: {args.output_file}...")
        bmp_writer.save_bmp(resized_bmp_image, args.output_file)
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
    main()
