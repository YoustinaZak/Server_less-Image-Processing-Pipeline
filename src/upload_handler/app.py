import json
import boto3
import os
import uuid

s3 = boto3.client("s3")

BUCKET_NAME = os.environ["SOURCE_BUCKET"]

def lambda_handler(event, context):
    body = json.loads(event.get("body") or "{}")

    filename = body["filename"]
    content_type = body["contentType"]

    key = f"uploads/{uuid.uuid4()}-{filename}"

    url = s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": BUCKET_NAME,
            "Key": key,
            "ContentType": content_type
        },
        ExpiresIn=300
    )

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json"
        },
        "body": json.dumps({
            "uploadUrl": url,
            "key": key
        })
    }