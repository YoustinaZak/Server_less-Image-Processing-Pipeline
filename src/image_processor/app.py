import json
import logging
import os
from io import BytesIO
from urllib.parse import unquote_plus

import boto3
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")

DESTINATION_BUCKET = os.environ.get("DESTINATION_BUCKET", "test-destination-bucket")
MAX_IMAGE_SIZE = (800, 800)
WATERMARK_TEXT = "MANARA PROJECT"


def process_image(image_bytes: bytes) -> bytes:
    """Resize an image, add a watermark, and return JPEG bytes."""
    with Image.open(BytesIO(image_bytes)) as original:
        image = original.convert("RGB")
        image.thumbnail(MAX_IMAGE_SIZE)

        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default()

        # Add a dark background behind the watermark for readability.
        left, top, right, bottom = draw.textbbox(
            (10, 10), WATERMARK_TEXT, font=font
        )
        padding = 5
        draw.rectangle(
            (
                left - padding,
                top - padding,
                right + padding,
                bottom + padding,
            ),
            fill=(0, 0, 0),
        )
        draw.text(
            (10, 10),
            WATERMARK_TEXT,
            fill=(255, 255, 255),
            font=font,
        )

        output = BytesIO()
        image.save(output, format="JPEG", quality=85)
        return output.getvalue()


def lambda_handler(event, context):
    """Process S3 object-created events delivered through SQS."""
    for record in event.get("Records", []):
        # SQS event source mappings wrap each message in an SQS record.
        message = json.loads(record["body"])

        # An SQS message can contain an S3 event notification.
        for s3_record in message.get("Records", []):
            if s3_record.get("eventSource") != "aws:s3":
                continue

            source_bucket = s3_record["s3"]["bucket"]["name"]
            source_key = unquote_plus(
                s3_record["s3"]["object"]["key"]
            )

            logger.info(
                "Processing s3://%s/%s",
                source_bucket,
                source_key,
            )

            response = s3.get_object(
                Bucket=source_bucket,
                Key=source_key,
            )
            original_bytes = response["Body"].read()
            processed_bytes = process_image(original_bytes)

            filename = os.path.basename(source_key)
            name, _ = os.path.splitext(filename)
            destination_key = f"processed/{name}.jpg"

            s3.put_object(
                Bucket=DESTINATION_BUCKET,
                Key=destination_key,
                Body=processed_bytes,
                ContentType="image/jpeg",
            )

            logger.info(
                "Saved processed image to s3://%s/%s",
                DESTINATION_BUCKET,
                destination_key,
            )

    return {"statusCode": 200, "body": "Processing completed"}
