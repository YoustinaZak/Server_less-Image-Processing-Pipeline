
import os
import io
import boto3
from PIL import Image, ImageDraw, ImageFont

s3 = boto3.client("s3")

DESTINATION_BUCKET = os.environ["DESTINATION_BUCKET"]


def process_image(image_bytes):
    image = Image.open(io.BytesIO(image_bytes))
    image = image.convert("RGB")

    image.thumbnail((800, 800))

    draw = ImageDraw.Draw(image)
    watermark = "MANARA PROJECT"

    font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), watermark, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    x = image.width - text_width - 20
    y = image.height - text_height - 20

    draw.rectangle(
        (x - 5, y - 5, x + text_width + 5, y + text_height + 5),
        fill=(0, 0, 0)
    )

    draw.text((x, y), watermark, fill=(255, 255, 255), font=font)

    output = io.BytesIO()
    image.save(output, format="JPEG", quality=85)

    return output.getvalue(), image.width, image.height


def lambda_handler(event, context):
    bucket = event["bucket"]
    key = event["key"]

    # Download original image
    response = s3.get_object(
        Bucket=bucket,
        Key=key
    )

    image_bytes = response["Body"].read()

    # Resize and watermark
    processed_bytes, width, height = process_image(image_bytes)

    # Generate destination key
    filename = key.split("/")[-1]
    output_key = f"processed/{filename.rsplit('.', 1)[0]}.jpg"

    # Upload processed image
    s3.put_object(
        Bucket=DESTINATION_BUCKET,
        Key=output_key,
        Body=processed_bytes,
        ContentType="image/jpeg"
    )

    return {
        "outputBucket": DESTINATION_BUCKET,
        "outputKey": output_key,
        "width": width,
        "height": height
    }
