"""
Example: ML Inference Pipeline using PipelineHandler

This example demonstrates how to build a machine learning inference pipeline
that loads features, runs predictions, and saves results.

Key concepts shown:
- Type-safe result handling with generics
- Error handling in process phase
- Metadata tracking (model version, confidence)
"""

from dataclasses import dataclass
from typing import Any

from worker_pipeline import DataRequirements, PipelineHandler, ProcessingResult


# Domain models
@dataclass
class Features:
    """Input features for ML model."""

    item_id: int
    feature_vector: list[float]


@dataclass
class Prediction:
    """ML prediction result."""

    label: str
    confidence: float
    probabilities: dict[str, float]


# Simulated ML components
class FakeMLModel:
    """Simulated ML model for the example."""

    version = "1.0.0"

    def predict(self, features: list[float]) -> dict[str, Any]:
        """Simulate prediction based on feature sum."""
        feature_sum = sum(features)

        # Simple classification based on sum
        if feature_sum > 5:
            return {
                "label": "positive",
                "confidence": 0.85 + (feature_sum - 5) * 0.01,
                "probabilities": {"positive": 0.85, "negative": 0.15},
            }
        elif feature_sum < -5:
            return {
                "label": "negative",
                "confidence": 0.90,
                "probabilities": {"positive": 0.10, "negative": 0.90},
            }
        else:
            return {
                "label": "neutral",
                "confidence": 0.60,
                "probabilities": {"positive": 0.35, "negative": 0.30, "neutral": 0.35},
            }


class FeatureStore:
    """Simulated feature store."""

    def __init__(self) -> None:
        self._features: dict[int, list[float]] = {
            1: [1.2, 3.4, 2.1, 0.5],  # Sum = 7.2 -> positive
            2: [-2.0, -3.0, -1.5, -0.5],  # Sum = -7.0 -> negative
            3: [0.1, -0.2, 0.3, -0.1],  # Sum = 0.1 -> neutral
            4: [float("nan"), 1.0, 2.0],  # Invalid features
        }
        self._predictions: dict[int, Prediction] = {}

    def get_features(self, item_id: int) -> list[float] | None:
        """Fetch features for an item."""
        return self._features.get(item_id)

    def save_prediction(self, item_id: int, prediction: Prediction) -> bool:
        """Save prediction result."""
        self._predictions[item_id] = prediction
        return True

    def get_prediction(self, item_id: int) -> Prediction | None:
        """Get saved prediction."""
        return self._predictions.get(item_id)


# Pipeline Handler
class InferenceHandler(PipelineHandler[Prediction]):
    """
    ML inference handler that runs predictions.

    Demonstrates:
    - Heavy ML processing in process() phase
    - Error handling for invalid features
    - Metadata tracking (model version, inference stats)
    """

    def __init__(self, model: FakeMLModel, store: FeatureStore):
        self.model = model
        self.store = store

    def get_data_requirements(self) -> DataRequirements:
        """No special requirements - features are fetched directly."""
        return DataRequirements()

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> Features | None:
        """
        GET phase: Fetch features from feature store.

        Args:
            item_id: Item ID to get features for
            requirements: Data requirements (not used here)

        Returns:
            Features object or None if not found
        """
        feature_vector = self.store.get_features(item_id)

        if feature_vector is None:
            return None

        return Features(item_id=item_id, feature_vector=feature_vector)

    def process(self, data: Features) -> ProcessingResult[Prediction]:
        """
        PROCESS phase: Run ML inference.

        This is where the heavy ML computation happens.
        NO I/O operations should be performed here.

        Args:
            data: Features from fetch_data()

        Returns:
            ProcessingResult with prediction or error
        """
        try:
            # Validate features
            for i, val in enumerate(data.feature_vector):
                if val != val:  # NaN check
                    return ProcessingResult.fail(
                        f"Invalid feature at index {i}: NaN value",
                        feature_index=i,
                    )

            # Run inference
            raw_prediction = self.model.predict(data.feature_vector)

            prediction = Prediction(
                label=raw_prediction["label"],
                confidence=min(raw_prediction["confidence"], 1.0),
                probabilities=raw_prediction["probabilities"],
            )

            return ProcessingResult.ok(
                prediction,
                model_version=self.model.version,
                feature_count=len(data.feature_vector),
            )

        except Exception as e:
            return ProcessingResult.fail(f"Inference failed: {e}")

    def save(self, item_id: Any, result: ProcessingResult[Prediction]) -> bool:
        """
        SAVE phase: Persist prediction results.

        Args:
            item_id: Item ID
            result: Processing result with prediction

        Returns:
            True if save successful
        """
        if result.data is None:
            return False

        return self.store.save_prediction(item_id, result.data)


def main() -> None:
    """Run the ML inference example."""
    print("=" * 60)
    print("ML Inference Pipeline Example")
    print("=" * 60)

    # Initialize components
    model = FakeMLModel()
    store = FeatureStore()
    handler = InferenceHandler(model, store)

    print(f"\nModel version: {model.version}")

    # Run predictions
    test_items = [1, 2, 3, 4, 999]  # 4 has NaN, 999 doesn't exist

    for item_id in test_items:
        print(f"\n{'─' * 40}")
        print(f"Processing item {item_id}...")

        result = handler.execute(item_id)

        print(f"Status: {result['status']}")

        if result["status"] == "success":
            prediction = store.get_prediction(item_id)
            if prediction:
                print(f"  Label: {prediction.label}")
                print(f"  Confidence: {prediction.confidence:.2%}")
                print(f"  Probabilities: {prediction.probabilities}")
                print(f"  Model version: {result.get('model_version')}")
                print(f"  Features used: {result.get('feature_count')}")
        else:
            print(f"  Error: {result.get('error')}")

    print("\n" + "=" * 60)
    print("ML Inference Pipeline Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
