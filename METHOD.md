## Source and scope

The Machine Learning Group at Université Libre de Bruxelles and Worldline collected European card transactions over two days in September 2013. The expected dataset contains 284,807 records and 492 fraud labels. These are source specifications. The loader checks both counts before training.

Use [OpenML 1597](https://www.openml.org/search?id=1597&type=data) first. A [TensorFlow mirror](https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv) supplies the same study when OpenML is unavailable. See the [original listing](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud), [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) and [Database Contents License](https://opendatacommons.org/licenses/dbcl/1-0/). Credit the authors and retain applicable notices. Check attribution and share-alike conditions before distributing a derived database. The source data stays outside version control.

## Data dictionary

| Field | Meaning |
|---|---|
| id | One-based source row number assigned before sorting |
| Time | Seconds since the first transaction |
| Amount | Recorded transaction amount in source units |
| V1 through V28 | Anonymised principal components with undisclosed original meanings |
| Class | Historical label, 1 for fraud and 0 for legitimate |
| score | Positive-class output from the fitted classifier |
| risk | High at or above the cutoff, medium from half the cutoff, low below that |
| flagged | High risk and eligible for review |

## Workflow

Reject missing or extra columns, nonnumeric and nonfinite values, negative times or amounts, and unexpected labels. Preserve raw observations including unusually large amounts and duplicates. Without transaction identifiers, identical rows cannot reliably be identified as recording errors.

Sort by elapsed seconds and split near 60%, 20% and 20%, moving tied times into the later block. Fit only on the earliest block. Replace amount with log(1 + amount) to compress its long tail. Keep elapsed hours and a repeating 24-hour sine and cosine pair. These represent relative time, with no assumed local clock. Standardize using training means and deviations.

Compare weighted logistic regression, random forest and histogram gradient boosting against a logistic model with random training-only undersampling to one fraud per twenty legitimate cases. Try two settings per weighted family. For each run, use the validation precision-recall curve to maximize F1 and prefer the higher cutoff on ties. Rank by F1, then fewer false positives, then average precision. Score the latest block once with the frozen winner. No refitting.

## Interpretation and limits

Precision measures how often alerts are correct. Recall measures what fraction of known frauds trigger alerts. F1 balances them equally. Average precision summarizes the precision-recall tradeoff across cutoffs. ROC-AUC measures ranking across positive and negative pairs.

Weights and sampling change the score scale. The medium band is a display convention. No calibration, review budget or real loss costs are supplied. Two historical days cannot establish future performance. Anonymisation prevents customer-level checks or confident business interpretations. Use results for study and human review only.

## Tools

Python, NumPy, Pandas, scikit-learn, imbalanced-learn, Joblib, SQLite, SQLAlchemy, Streamlit, Plotly, Seaborn, Matplotlib, Jupyter, Pytest and Git.
