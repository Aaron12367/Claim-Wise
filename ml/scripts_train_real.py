from ml.pipelines.train import train_from_csv
from ml.config import DatasetConfig, TrainingConfig
import json, hashlib
from pathlib import Path

src = Path('ml/data/insurance.csv')
art = train_from_csv(
    dataset_path='ml/data/insurance_ml_training.csv',
    output_dir='ml/artifacts',
    dataset_config=DatasetConfig(
        text_columns=('claim_text', 'diagnosis_code'),
        label_column='initial_label',
        numeric_features=('age', 'bmi', 'children', 'charges'),
        categorical_features=('sex', 'smoker', 'region'),
        risk_column='risk_score',
        fraud_column='',
    ),
    training_config=TrainingConfig(test_size=0.2, random_state=42, structured_model='decision_tree'),
    dataset_kind='real',
    dataset_metadata={
        'domain': 'health_insurance_cost',
        'label_unit': 'record',
        'source_name': 'Kaggle Medical Cost Personal Datasets (insurance.csv)',
        'source_url': 'https://www.kaggle.com/datasets/mirichoi0218/insurance',
        'source_sha256': hashlib.sha256(src.read_bytes()).hexdigest(),
        'sha256': hashlib.sha256(Path('ml/data/insurance_ml_training.csv').read_bytes()).hexdigest(),
        'synthetic_rows': 0,
        'label_definition': 'high_cost_risk when charges >= median(charges) of real dataset; else standard_cost_risk. Derived deterministically from real charges.',
        'note': 'Real health-insurance cost dataset. Risk score is normalized real charges (charges/max). No claim-level fraud label exists; fraud_score is null. Not an Indian claim-fraud model.',
    },
)
print(json.dumps(art.metrics, indent=2))
