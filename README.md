# Serverless Image Processing Pipeline

A cloud-native, event-driven image processing system built on **AWS** using S3, SQS, AWS Lambda, Step Functions, DynamoDB, API Gateway, and SNS.

The application allows users to upload images through a REST API, automatically validates and processes them, stores the resulting images in Amazon S3, persists processing metadata in DynamoDB, and sends email notifications when processing succeeds or fails.

The project demonstrates serverless architecture, asynchronous event processing, workflow orchestration, IAM-based security, and fault handling using AWS managed services.

---

## 📌 Table of Contents

- [Architecture Overview](#-architecture-overview)
- [How It Works](#-how-it-works)
- [AWS Services](#-aws-services)
- [Project Structure](#-project-structure)
- [Implementation Details](#-implementation-details)
- [Deployment Configuration](#-deployment-configuration)
- [Testing](#-testing)
- [Security Considerations](#-security-considerations)
- [Cost Considerations](#-cost-considerations)
- [Future Improvements](#-future-improvements)

---

## 🏗️ Architecture Overview

The system follows an event-driven, serverless architecture. Image uploads trigger an asynchronous processing pipeline, while AWS Step Functions orchestrates the individual processing stages.

![Architecture Diagram](architecture/architecture.png)


### Architecture Flow

```text
                  Client
                    |
                    v
              API Gateway
                    |
                    v
           Upload URL Generator
                 Lambda
                    |
                    v
            Presigned S3 URL
                    |
                    v
              Source S3
                    |
              Object Created
                    |
                    v
                  SQS
                    |
                    v
            Workflow Starter
                 Lambda
                    |
                    v
             Step Functions
                    |
          +---------+----------+
          |         |          |
          v         v          v
       Validate  Process    Save Metadata
        Image     Image       & Notify
       Lambda    Lambda       Lambda
          |         |          |
          |         v          +----------+
          |    Destination S3             |
          |                               v
          |                          DynamoDB
          |                               |
          |                               |
          +-------------------------------+
                                          |
                                          v
                                         SNS
                                          |
                                          v
                                    Email Notification
```

The workflow also includes a failure-handling path. If a processing stage fails, Step Functions catches the error and publishes a failure notification through SNS.

---

## ⚙️ How It Works

### 1. Secure Image Upload

The client sends a request to API Gateway:

`POST /upload-url`

The Upload URL Generator Lambda:

1. Receives the image filename and content type.
2. Generates a unique S3 object key.
3. Creates a presigned S3 PUT URL.
4. Returns the URL and object key to the client.

The client uploads the image directly to the source S3 bucket without exposing AWS credentials.

Presigned URLs are configured with a limited expiration time.

### 2. Event-Driven Processing Trigger

When an image is uploaded:

1. Amazon S3 generates an object-created event.
2. The event is sent to an SQS queue.
3. The Workflow Starter Lambda is triggered by the SQS event source mapping.
4. The Lambda extracts the source bucket and object key.
5. It starts a new AWS Step Functions execution.

This decouples image uploads from image processing, allowing the system to process uploads asynchronously.

### 3. Workflow Orchestration with Step Functions

AWS Step Functions coordinates the processing pipeline through three main stages.

**Stage 1: Image Validation**

The Image Validator Lambda:

- Verifies that the uploaded image belongs to the expected source bucket.
- Checks that the object is under the `uploads/` prefix.
- Retrieves object metadata using S3 `HeadObject`.
- Validates the image content type against the supported formats.
- Extracts file size and upload timestamp.

Supported content types:

- JPEG
- PNG
- WebP

**Stage 2: Image Processing**

The Image Processor Lambda:

- Downloads the original image from S3.
- Uses Pillow (Python Imaging Library) to process the image.
- Converts the image to RGB.
- Resizes it while preserving its aspect ratio, with maximum dimensions of 800 × 800 pixels.
- Adds a `MANARA PROJECT` watermark.
- Converts the resulting image to JPEG.
- Uploads the processed image to the destination S3 bucket under the `processed/` prefix.

**Stage 3: Metadata Storage and Notification**

The Metadata Notifier Lambda:

- Receives the validation and processing results.
- Creates a metadata record.
- Stores the record in Amazon DynamoDB.
- Publishes a successful processing notification through Amazon SNS.

The stored metadata includes:

| Attribute | Description |
|---|---|
| `imageId` | Unique source image identifier |
| `sourceBucket` | Original S3 bucket |
| `sourceKey` | Original image object key |
| `uploadTime` | Original upload timestamp |
| `processedAt` | Processing completion timestamp |
| `status` | Processing status |
| `outputBucket` | Destination S3 bucket |
| `outputKey` | Processed image object key |
| `dimensions` | Processed image dimensions |

### 4. Failure Handling

The Step Functions workflow includes retry and error-catching mechanisms.

- Transient Lambda service errors are retried using exponential backoff.
- Processing errors are caught using `Catch` states.
- Failed executions are routed to a dedicated failure notification state.
- Amazon SNS sends an email containing the failure details.

An SQS Dead-Letter Queue (DLQ) is also part of the queue-level failure-handling design for messages that cannot be successfully consumed by the Workflow Starter.

---

## ☁️ AWS Services

| Service | Responsibility |
|---|---|
| Amazon API Gateway | Exposes the image upload URL generation endpoint |
| AWS Lambda | Generates upload URLs, validates images, processes images, and handles metadata |
| Amazon S3 | Stores original and processed images |
| Amazon SQS | Buffers image upload events |
| Amazon SQS DLQ | Isolates messages that repeatedly fail consumption |
| AWS Step Functions | Orchestrates the image processing workflow |
| Amazon DynamoDB | Stores image processing metadata |
| Amazon SNS | Sends success and failure email notifications |
| AWS IAM | Controls permissions between services |

---

## 📁 Project Structure

```text
serverless-image-processing/
│
├── README.md
├── requirements.txt
├── .gitignore
│
├── architecture/
│   ├── architecture.drawio
│   └── architecture.png
│
├── src/
│   ├── upload_handler/
│   │   └── app.py
│   │
│   ├── workflow_starter/
│   │   └── app.py
│   │
│   ├── image_validator/
│   │   └── app.py
│   │
│   ├── image_processor/
│   │   └── app.py
│   │
│   └── metadata_notifier/
│       └── app.py
│
├── infrastructure/
│   ├── step-functions/
│   │   └── image-processing-workflow.json
│   │
│   ├── iam/
│   │
│   ├── sns/
│   │   └── README.md
│   │
│   └── deployment/
│
└── tests/
    └── test_image_processor.py
```

---

## 🛠️ Implementation Details

### Lambda Functions

| Function | Responsibility |
|---|---|
| Upload URL Generator | Generates presigned S3 upload URLs |
| Workflow Starter | Consumes SQS events and starts Step Functions executions |
| Image Validator | Validates image location, metadata, and content type |
| Image Processor | Resizes, watermarks, converts, and uploads images |
| Metadata Notifier | Stores processing metadata and publishes SNS notifications |

### Step Functions Workflow

The state machine uses the optimized Lambda integration:

`arn:aws:states:::lambda:invoke`

This allows Step Functions to invoke Lambda functions and process their responses directly.

The workflow uses:

- `ResultSelector` to extract relevant Lambda response fields.
- `ResultPath` to preserve and organize workflow data.
- `Retry` for transient service errors.
- `Catch` to route failures to notification handling.
- SNS integration for failure notifications.

### DynamoDB Data Model

**Table:** `manara-image-metadata`

| Configuration | Value |
|---|---|
| Partition key | `imageId` |
| Key type | String |
| Billing mode | On-demand |
| Table class | Standard |

Each successfully processed image receives a metadata record.

### S3 Storage Organization

The source bucket stores original uploads under:

```text
uploads/
    image-id-original.png
```

The destination bucket stores processed images under:

```text
processed/
    image-id-original.jpg
```

The original images and processed outputs are kept in separate buckets to maintain a clear separation between input and output data.

---

## 🚀 Deployment Configuration

### Prerequisites

- An AWS account.
- AWS CLI (optional, for CLI-based administration).
- Python 3.12.
- An AWS region with the required services available.
- Git and GitHub.
- Pillow for image processing.

### AWS Configuration

The project was implemented in:

```text
Region: eu-north-1
Runtime: Python 3.12
Architecture: x86_64
```

### Environment Variables

Configure the following environment variables for the relevant Lambda functions.

| Lambda Function | Variable | Description |
|---|---|---|
| Upload URL Generator | `SOURCE_BUCKET` | Source S3 bucket name |
| Workflow Starter | `STATE_MACHINE_ARN` | Step Functions state machine ARN |
| Image Validator | `SOURCE_BUCKET` | Expected source bucket name |
| Image Processor | `DESTINATION_BUCKET` | Destination S3 bucket name |
| Metadata Notifier | `DYNAMODB_TABLE` | DynamoDB table name |
| Metadata Notifier | `SNS_TOPIC_ARN` | SNS topic ARN |

### IAM Configuration

Each Lambda function uses a dedicated execution role with only the permissions required for its responsibilities.

Examples include:

- S3 `GetObject` for image validation and processing.
- S3 `PutObject` for processed image uploads.
- SQS polling permissions for the Workflow Starter.
- Step Functions `StartExecution` permission for the Workflow Starter.
- Lambda invocation permissions for the Step Functions execution role.
- DynamoDB `PutItem` for the Metadata Notifier.
- SNS `Publish` for success and failure notifications.

The Step Functions execution role and Lambda execution roles are configured separately.

### Image Processor Dependencies

The Image Processor requires Pillow.

Its deployment package must include Pillow and its compatible dependencies for the Lambda runtime and architecture.

Example packaging commands for a Linux environment:

```bash
mkdir -p deployment/image_processor

python3 -m pip install Pillow \
    -t deployment/image_processor

cp src/image_processor/app.py \
    deployment/image_processor/

cd deployment/image_processor

zip -r ../image_processor.zip .

cd ../..
```

Upload the resulting deployment package to the Image Processor Lambda function.

---

## 🧪 Testing

The project includes local tests for the image processing functionality.

### Local Unit Tests

Install dependencies:

```bash
pip install -r requirements.txt
```

Run:

```bash
pytest -v
```

The image processing tests cover:

- Resizing large images to the configured maximum dimensions.
- Preserving the dimensions of images already within the size limit.
- Producing JPEG output.

### End-to-End AWS Testing

The deployed pipeline was tested by uploading images through the API Gateway upload flow.

The following behaviors were verified:

| Test | Expected Result |
|---|---|
| Request upload URL | API returns a presigned URL |
| Upload image | Source S3 bucket receives the image |
| S3 event notification | SQS receives the event |
| SQS consumption | Workflow Starter Lambda is invoked |
| Workflow initiation | Step Functions execution starts |
| Image validation | Uploaded image passes validation |
| Image processing | Resized and watermarked JPEG is generated |
| Destination upload | Processed image appears in destination S3 |
| Metadata persistence | DynamoDB receives the image metadata |
| Success notification | SNS sends completion email |
| Failure notification | SNS sends failure email when workflow errors are caught |

---

## 🔐 Security Considerations

Security is an important part of the architecture.

- **Presigned URLs:** Clients upload directly to S3 without receiving AWS credentials.
- **Least Privilege IAM:** Each execution role receives only the permissions required by its Lambda function.
- **Private S3 Storage:** Buckets should remain private, with no public object access.
- **Limited URL Expiration:** Presigned upload URLs expire after a short period.
- **SQS Access Control:** Queue policies restrict which services can publish messages.
- **Environment Variables:** Resource configuration is kept outside application source code.
- **Credential Protection:** AWS access keys and secrets must never be committed to the Git repository.

---

## 💰 Cost Considerations

The architecture uses serverless and pay-per-use AWS services.

Potential charges include:

- Lambda execution duration and requests.
- S3 storage and API requests.
- SQS requests.
- Step Functions state transitions.
- DynamoDB read/write requests and storage.
- SNS notifications.
- API Gateway requests.
- CloudWatch log ingestion and retention.

Actual costs depend on upload volume, image size, processing duration, storage retention, and AWS pricing in the selected region.

For development environments, consider:

- Setting CloudWatch log retention periods.
- Configuring S3 lifecycle policies.
- Deleting unused test objects.
- Monitoring AWS Budgets and billing alerts.
- Removing resources when the project is no longer in use.

---


## 🎯 Project Goals

This project was developed to demonstrate practical experience with:

- Designing event-driven serverless architectures.
- Building asynchronous processing pipelines.
- Orchestrating distributed workflows using AWS Step Functions.
- Implementing S3 event notifications and SQS-based decoupling.
- Developing Python-based AWS Lambda functions.
- Managing permissions through AWS IAM.
- Persisting application metadata with DynamoDB.
- Implementing success and failure notifications with SNS.
- Testing and troubleshooting distributed cloud applications.

---

**Built with AWS | Python | Pillow | Serverless Architecture**