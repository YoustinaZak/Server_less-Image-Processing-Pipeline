
import os
import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")

SOURCE_BUCKET = os.environ["SOURCE_BUCKET"]

ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp"
}

def lambda_handler(event, context):
    bucket = event["bucket"]
    key = event["key"]

    if bucket != SOURCE_BUCKET:
        raise ValueError("Unexpected source bucket.")

    if not key.startswith("uploads/"):
        raise ValueError("Invalid image location.")

    try:
        response = s3.head_object(
            Bucket=bucket,
            Key=key
        )
    except ClientError as error:
        raise ValueError(
            f"Unable to access uploaded image: {key}"
        ) from error

    content_type = response.get("ContentType", "")
    size_bytes = response.get("ContentLength", 0)

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError(
            f"Unsupported image type: {content_type}"
        )

    return {
        "valid": True,
        "imageId": f"{bucket}/{key}",
        "bucket": bucket,
        "key": key,
        "contentType": content_type,
        "sizeBytes": size_bytes,
        "uploadTime": response["LastModified"].isoformat()
    }
