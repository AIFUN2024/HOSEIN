import math
from typing import List # For type hinting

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

if __name__ == '__main__':
    # Example Usage (optional, for testing)
    # Original 2x2 image
    # P0 P1
    # P2 P3
    original_pixels = [
        [10, 20], # Row 0
        [30, 40]  # Row 1
    ]
    orig_w, orig_h = 2, 2

    # Resize to 4x4
    new_w, new_h = 4, 4
    resized_pixels = resize_nearest_neighbor(original_pixels, orig_w, orig_h, new_w, new_h)

    print(f"Original ({orig_w}x{orig_h}):")
    for row in original_pixels:
        print(row)

    print(f"\nResized to {new_w}x{new_h} (Nearest Neighbor):")
    if resized_pixels:
        for row in resized_pixels:
            print(row)
    else:
        print("Resizing failed or resulted in empty image.")

    # Test case: upscale 1x1 to 2x2
    # P0 -> P0 P0
    #       P0 P0
    one_by_one = [[100]]
    print(f"\nOriginal (1x1): {one_by_one}")
    resized_one_by_one = resize_nearest_neighbor(one_by_one, 1, 1, 2, 2)
    print("Resized to 2x2:")
    for row in resized_one_by_one:
        print(row)

    # Test case: downscale 2x2 to 1x1
    # P0 P1 -> P0 (picks top-left of the corresponding block)
    # P2 P3
    print(f"\nOriginal (2x2): {original_pixels}")
    resized_to_one = resize_nearest_neighbor(original_pixels, 2, 2, 1, 1)
    print("Resized to 1x1:")
    for row in resized_to_one:
        print(row)

    # Test case: resize to 3x2 from 2x2
    print(f"\nOriginal (2x2): {original_pixels}")
    resized_3x2 = resize_nearest_neighbor(original_pixels, 2, 2, 3, 2) # width=3, height=2
    print("Resized to 3x2:")
    for row in resized_3x2:
        print(row)

    # Test case: new width or height is zero
    print("\nTest resizing to 0 width:")
    empty_pixels = resize_nearest_neighbor(original_pixels, orig_w, orig_h, 0, new_h)
    print(empty_pixels)

    print("\nTest resizing with empty input:")
    empty_pixels_input = resize_nearest_neighbor([], 0, 0, 2, 2)
    print(empty_pixels_input)

    # Test inconsistent pixel_data
    try:
        print("\nTest inconsistent pixel_data:")
        inconsistent_pixels = [[1,2,3], [4,5]]
        resize_nearest_neighbor(inconsistent_pixels, 3, 2, 2, 2)
    except ValueError as e:
        print(f"Caught expected error: {e}")
