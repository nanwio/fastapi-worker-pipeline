"""
Example: ETL Pipeline using PipelineHandler

This example demonstrates how to build an Extract-Transform-Load pipeline
that normalizes user data from a raw source to a clean format.

Key concepts shown:
- Custom DataRequirements for validation
- ProcessingResult.ok() and .fail() factories
- Separation of fetch/process/save phases
"""

from dataclasses import dataclass
from typing import Any

from worker_pipeline import DataRequirements, PipelineHandler, ProcessingResult


# Domain models
@dataclass
class RawUserRecord:
    """Raw user data from source system."""

    id: int
    name: str
    email: str
    phone: str | None = None


@dataclass
class NormalizedUser:
    """Cleaned and normalized user data."""

    id: int
    name: str
    normalized_email: str
    phone_digits: str | None


# Simulated database
class UserDatabase:
    """Simulated database for the example."""

    def __init__(self) -> None:
        self._raw_users: dict[int, dict[str, Any]] = {
            1: {"id": 1, "name": "  John Doe  ", "email": "JOHN@Example.COM", "phone": "(555) 123-4567"},
            2: {"id": 2, "name": "jane smith", "email": "Jane.Smith@COMPANY.org", "phone": None},
            3: {"id": 3, "name": "BOB WILSON", "email": "bob@test.net", "phone": "555.987.6543"},
        }
        self._normalized_users: dict[int, NormalizedUser] = {}

    def get_raw_user(self, user_id: int) -> dict[str, Any] | None:
        """Fetch raw user data."""
        return self._raw_users.get(user_id)

    def save_normalized_user(self, user: NormalizedUser) -> bool:
        """Save normalized user data."""
        self._normalized_users[user.id] = user
        return True

    def get_normalized_user(self, user_id: int) -> NormalizedUser | None:
        """Get normalized user (for verification)."""
        return self._normalized_users.get(user_id)


# Pipeline Handler
class UserNormalizationHandler(PipelineHandler[NormalizedUser]):
    """
    ETL handler that normalizes user data.

    Demonstrates:
    - Validating required fields via DataRequirements
    - Heavy processing in process() without I/O
    - Transactional save in save()
    """

    def __init__(self, db: UserDatabase):
        self.db = db

    def get_data_requirements(self) -> DataRequirements:
        """Define what fields are required for normalization."""
        return DataRequirements(
            required_fields=["id", "name", "email"],
            optional_fields=["phone"],
        )

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> dict[str, Any] | None:
        """
        GET phase: Fetch raw user data.

        Args:
            item_id: User ID to fetch
            requirements: Data requirements for validation

        Returns:
            Raw user data dict or None if not found
        """
        raw_data = self.db.get_raw_user(item_id)

        if raw_data is None:
            return None

        # Validate required fields
        missing = requirements.validate(raw_data)
        if missing:
            raise ValueError(f"Missing required fields: {missing}")

        return raw_data

    def process(self, data: dict[str, Any]) -> ProcessingResult[NormalizedUser]:
        """
        PROCESS phase: Normalize user data.

        This is where heavy processing happens.
        NO I/O operations should be performed here.

        Args:
            data: Raw user data from fetch_data()

        Returns:
            ProcessingResult with normalized user or error
        """
        try:
            # Normalize name: trim whitespace, title case
            normalized_name = data["name"].strip().title()

            # Normalize email: lowercase
            normalized_email = data["email"].lower().strip()

            # Validate email format (basic check)
            if "@" not in normalized_email:
                return ProcessingResult.fail(
                    f"Invalid email format: {normalized_email}",
                    original_email=data["email"],
                )

            # Normalize phone: extract digits only
            phone = data.get("phone")
            phone_digits = None
            if phone:
                phone_digits = "".join(c for c in phone if c.isdigit())
                if len(phone_digits) < 10:
                    phone_digits = None  # Invalid phone, ignore

            # Create normalized user
            normalized = NormalizedUser(
                id=data["id"],
                name=normalized_name,
                normalized_email=normalized_email,
                phone_digits=phone_digits,
            )

            return ProcessingResult.ok(
                normalized,
                transformations_applied=["name_titlecase", "email_lowercase", "phone_digits_only"],
            )

        except Exception as e:
            return ProcessingResult.fail(f"Normalization failed: {e}")

    def save(self, item_id: Any, result: ProcessingResult[NormalizedUser]) -> bool:
        """
        SAVE phase: Persist normalized user.

        Args:
            item_id: User ID (for logging/verification)
            result: Processing result with normalized user

        Returns:
            True if save successful
        """
        if result.data is None:
            return False

        return self.db.save_normalized_user(result.data)


def main() -> None:
    """Run the ETL example."""
    print("=" * 60)
    print("ETL Pipeline Example: User Normalization")
    print("=" * 60)

    # Initialize
    db = UserDatabase()
    handler = UserNormalizationHandler(db)

    # Process all users
    for user_id in [1, 2, 3, 999]:  # 999 doesn't exist
        print(f"\nProcessing user {user_id}...")
        result = handler.execute(user_id)

        print(f"  Status: {result['status']}")

        if result["status"] == "success":
            normalized = db.get_normalized_user(user_id)
            if normalized:
                print(f"  Normalized name: {normalized.name}")
                print(f"  Normalized email: {normalized.normalized_email}")
                print(f"  Phone digits: {normalized.phone_digits}")
                print(f"  Transformations: {result.get('transformations_applied', [])}")
        else:
            print(f"  Error: {result.get('error', 'Unknown error')}")

    print("\n" + "=" * 60)
    print("ETL Pipeline Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
