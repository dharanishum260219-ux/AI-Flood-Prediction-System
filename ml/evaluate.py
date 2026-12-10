"""Evaluate the demonstration model on a random holdout of synthetic rows."""
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from ml.data_preprocessing import load_dataset, prepare_xy
from ml.predict import load_model

def evaluate():
    frame = load_dataset()
    X, y = prepare_xy(frame)
    _, X_test, _, y_test = train_test_split(X, y, test_size=.22, random_state=42, stratify=y)
    model = load_model()["model"]
    predictions = model.predict(X_test)
    print("Confusion matrix:\n", confusion_matrix(y_test, predictions))
    print(classification_report(y_test, predictions, zero_division=0))
    print("Synthetic-data metrics are for software demonstration only.")

if __name__ == "__main__":
    evaluate()
