# MLOps Fraud Detection

An end-to-end fraud-detection project covering exploratory analysis, model training and tracking, and a real-time AWS inference pipeline. The training workflow uses the IEEE-CIS Fraud Detection dataset. At inference time, transaction records arrive through Amazon Kinesis Data Streams, are scored by an AWS Lambda function packaged as a container image, and are written to a predictions stream.

![AWS real-time fraud detection pipeline](images/AWS-stream-pipeline.png)

## Architecture

1. Explore and prepare the transaction and identity data in the Jupyter notebooks.
2. Train and evaluate an XGBoost classifier, tracking the run and model with MLflow. The workflow also saves categorical label encoders.
3. Store the MLflow model artifacts and label encoders in S3.
4. Send transaction records to the input Kinesis stream. A Lambda event source mapping invokes the containerized inference function.
5. Lambda decodes each record, applies the saved encoders, loads the selected MLflow model, and publishes a fraud prediction to the output Kinesis stream.

```mermaid
flowchart LR
	subgraph Training[Model development]
		Dataset[IEEE-CIS dataset] --> Notebook[EDA and training notebooks]
		Notebook --> MLflow[MLflow model and run]
		Notebook --> Encoders[Label encoders]
		MLflow --> Artifacts[(S3 model artifacts)]
		Encoders --> Artifacts
	end

	subgraph Inference[Real-time inference]
		Transactions[Transaction records] --> InputStream[Kinesis input stream]
		InputStream --> EventMapping[Lambda event source mapping]
		EventMapping --> Lambda[Containerized Lambda inference]
		Artifacts --> Lambda
		Lambda --> OutputStream[Kinesis predictions stream]
		OutputStream --> Consumer[Downstream consumer or alerting]
	end

	Terraform[Terraform] -. provisions .-> InputStream
	Terraform -. provisions .-> Lambda
	Terraform -. provisions .-> OutputStream
	Terraform -. provisions .-> Artifacts
```

Terraform provisions the Kinesis streams, S3 bucket, ECR repository, Lambda function, event source mapping, and related IAM permissions. The Lambda execution role needs access to the model artifacts and prediction stream.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `Notebooks/` | EDA, feature engineering, model training notebook, evaluation report, and streaming experiments. |
| `deployment/` | Lambda handler, model-loading and inference code, Python dependencies, Dockerfile, and unit-test fixtures. |
| `test_data/` | Sample transaction record and helper for preparing test data. |
| `terraform/` | Infrastructure configuration and reusable ECR, Kinesis, Lambda, and S3 modules, with staging and production variable files. |
| `scripts/deploy_manual.sh` | Example manual Lambda configuration and model-bucket synchronization script. |
| `images/` | Pipeline architecture image. |

## Prerequisites

- Python 3.9 for the deployment package and Docker image.
- Docker, Terraform 1.0 or later, and the AWS CLI for container builds and infrastructure deployment.
- An AWS account with credentials configured for the CLI and permissions to create the resources defined in Terraform.
- A trained MLflow model and matching `label_encoders.pkl` accessible in S3. Inference uses the MLflow run ID to locate the model.
- The source transaction data for notebook work. The dataset is not bundled with this repository; obtain it from the IEEE-CIS Fraud Detection Kaggle competition.

## Model Development

Start with `Notebooks/EDA  & Feature Engg.ipynb` for exploration and feature preparation, then use `Notebooks/ Modeling.ipynb` to train and evaluate the XGBoost model. The modeling workflow logs the model and metrics to MLflow and writes categorical encoders used by the inference service. `Notebooks/classification_report.txt` contains a saved evaluation report.

The notebook includes environment-specific MLflow tracking and data locations. Configure those for your own environment before running it, and upload the generated model artifacts and encoders to the S3 locations expected by the deployment.

## Run Tests

From the repository root, install the deployment dependencies and run the unit tests:

```bash
cd deployment
pipenv install --dev
cd ..
python -m pytest deployment/unit_tests
```

The tests cover base64 record decoding and the model service's Kinesis-event handling. For AWS-backed inference, also provide AWS credentials and the S3 model/encoder artifacts referenced by the function configuration.

## Deploy Infrastructure

Review `terraform/vars/stg.tfvars` or `terraform/vars/prod.tfvars` and adjust resource names, paths, and account-specific settings for your environment. The Terraform configuration currently uses an S3 remote-state backend named `tf-state-fraud-detection` in `us-east-1`; that bucket must exist before Terraform initialization. The configuration also builds and pushes a Docker image to ECR using the local AWS CLI and Docker, so both must be authenticated and available where Terraform runs.

Example commands from the Terraform directory:

```bash
cd terraform
terraform init
terraform plan -var-file=vars/prod.tfvars
terraform apply -var-file=vars/prod.tfvars
```

The checked-in staging and production variable files are examples, not ready-to-apply environment definitions. In particular, verify their source paths, names, region, account access, remote-state bucket, and model artifact bucket before applying. Terraform creates the infrastructure; publish a compatible model and its encoders to the configured S3 bucket before invoking the Lambda function.

## Stream a Test Record

After deploying and configuring the model, send a JSON transaction record to the input stream. The stream names are formed from the configured name and `project_id` (with the checked-in defaults, production uses `prod_input_transactions-mlops-project` and `prod_fraud_predictions-mlops-project`).

```bash
aws kinesis put-record \
	--stream-name <input-stream-name> \
	--partition-key "transaction-1" \
	--data "$(base64 < test_data/test_data.json | tr -d '\n')"
```

Read the output stream to inspect predictions. The inference response includes the model name, model run ID, `isFraud` prediction, and transaction ID. Additional AWS CLI examples are in `deployment/readme.md` and `Notebooks/streaming/readme.md`.

## Configuration Notes

The inference function reads `PREDICTIONS_STREAM_NAME`, `RUN_ID`, and optional model-location settings from its environment. It uses S3 bucket and MLflow experiment defaults in `deployment/model.py` unless overridden. Keep the model run ID, model artifacts, label encoders, and inference dependencies aligned; they are part of the same model release.

Before deployment, resolve or verify these mismatches in the checked-in configuration:

- The ECR module's build command uses the repository root as its Docker build context, but the Dockerfile is under `deployment/`. The deployment Dockerfile also copies `lambda_function.py` but not the imported `model.py`.
- Terraform sets `MODEL_BUCKET`, while the inference code reads `S3_BUCKET_NAME` for model and encoder lookups. Ensure both components use the same bucket setting.
- The staging variable file points to `../lambda_function.py`, which does not match the repository layout.

## Future Enhancements

The following capabilities are planned and are not implemented in the current repository:

- Add a GitHub Actions CI/CD workflow to run tests, build and publish the Lambda container image, and automate deployment.
- Expand automated test coverage and use the checks as a deployment gate.
- Add model and data monitoring, including prediction quality metrics, drift detection, and alerts.
- Automate model retraining and evaluation, with validation before a new model version is promoted to inference.
