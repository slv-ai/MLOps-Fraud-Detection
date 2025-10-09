from pathlib import Path
import json
import sys
# sys.path.append(str(Path(__file__).resolve().parents[2]))
# sys.path.append(str(Path(__file__).resolve().parents[2]) + '/deployment')

from deployment import model

def read_text(file):
    test_directory= Path(__file__).parent
    with open(test_directory / file,'rt',encoding = 'utf-8') as f_in:
        return f_in.read().strip()

def read_json(file):
    test_directory= Path(__file__).parent
    with open(test_directory / file,'rt',encoding = 'utf-8') as f:
        return json.load(f)

def test_base64_decode():
    base64_input = read_text('data.b64')

    actual_result=model.base64_decode(base64_input)
    expected_result = read_json('data.json')
    assert actual_result == expected_result

class ModelMock:
    def __init__(self,value):
        self.value=value
    def predict(self,x):
        n= len(x)
        return [self.value]* n

def test_lambda_handler():
    model_mock = ModelMock(10)
    model_version = 'test123'
    model_service = model.ModelService(model_mock,model_version)
    base64_input = read_text('data.b64')
    event = {
        "Records" : [
            {
                "kinesis": {
                    "data":base64_input,
                },
            }
        ]
    }
    actual_predctions = model_service.lambda_handler(event)
    expected_predictions ={
        'predictions' : [
            {
                'model':'fraud-detection-model',
                'version': model_version,
                'prediction' :{
                    'isFraud' : 0,
                    'TransactionID' : 2987000
                },
            }
        ]
    }
    assert actual_predctions == expected_predictions
