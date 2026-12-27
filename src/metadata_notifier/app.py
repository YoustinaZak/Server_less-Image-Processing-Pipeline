
import os
import json
from datetime import datetime, timezone

import boto3

dynamodb = boto3.resource("dynamodb")
sns = boto3.client("sns")

TABLE_NAME = os.environ["DYNAMODB_TABLE"]
SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]

table = dynamodb.Table(TABLE_NAME)


def unwrap_result(result):
    """
    Step Functions optimized Lambda integration
    wraps the Lambda response inside Payload.
    """
    if isinstance(result, dict) and "Payload" in result:
        return result["Payload"]

    return result


def lambda_handler(event, context):
    """
    Expected workflow input:

    {
        "bucket": "...",
        "key": "...",
        "validationResult": {
            "Payload": {
                "valid": true,
                "imageId": "...",
                "uploadTime": "..."
            }
        },
        "processingResult": {
            "Payload": {
                "outputBucket": "...",
                "outputKey": "...",
                "width": 800,
                "height": 600
            }
        }
    }
    """

    # 1. Extract previous Lambda results.
    validation = unwrap_result(event["validationResult"])
    processing = unwrap_result(event["processingResult"])

    image_id = validation["imageId"]

    # 2. Prepare metadata.
    processed_at = datetime.now(timezone.utc).isoformat()

    item = {
        "imageId": image_id,
        "sourceBucket": validation["bucket"],
        "sourceKey": validation["key"],
        "uploadTime": validation["uploadTime"],
        "processedAt": processed_at,
        "status": "COMPLETED",
        "outputBucket": processing["outputBucket"],
        "outputKey": processing["outputKey"]
    }

    # 3. Store image dimensions if available.
    if "width" in processing and "height" in processing:
        item["dimensions"] = {
            "width": int(processing["width"]),
            "height": int(processing["height"])
        }

    # 4. Save metadata in DynamoDB.
    table.put_item(Item=item)

    # 5. Publish successful processing notification.
    notification = {
        "message": "Image processing completed successfully.",
        "imageId": image_id,
        "status": "COMPLETED",
        "outputBucket": processing["outputBucket"],
        "outputKey": processing["outputKey"],
        "processedAt": processed_at
    }

    sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject="Image processing completed",
        Message=json.dumps(notification)
    )

    # 6. Return workflow result.
    return {
        "imageId": image_id,
        "status": "COMPLETED",
        "outputBucket": processing["outputBucket"],
        "outputKey": processing["outputKey"]
    }
