import json
import os
import boto3

stepfunctions = boto3.client("stepfunctions")

STATE_MACHINE_ARN = os.environ["STATE_MACHINE_ARN"]


def lambda_handler(event, context):

    print("RECEIVED EVENT:")
    print(json.dumps(event, indent=2))

    records = event.get("Records", [])

    print(f"Number of SQS records: {len(records)}")

    for record in records:

        print("SQS MESSAGE BODY:")
        message_body = json.loads(record["body"])

        print(json.dumps(message_body, indent=2))

        # Ignore S3 test notification events
        if message_body.get("Event") == "s3:TestEvent":
            print("Received S3 test event. Skipping.")
            continue

        for s3_record in message_body.get("Records", []):

            bucket = s3_record["s3"]["bucket"]["name"]
            key = s3_record["s3"]["object"]["key"]

            print(f"Bucket: {bucket}")
            print(f"Key: {key}")

            execution_input = {
                "bucket": bucket,
                "key": key
            }

            response = stepfunctions.start_execution(
                stateMachineArn=STATE_MACHINE_ARN,
                input=json.dumps(execution_input)
            )

            print("STEP FUNCTIONS EXECUTION STARTED:")
            print(response["executionArn"])

    return {
        "statusCode": 200,
        "message": "Processing completed"
    }