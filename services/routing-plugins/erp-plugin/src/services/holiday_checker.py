"""
Holiday Checker Service - Check if date is toll-free
"""

from datetime import date, datetime
from typing import Optional
from sqlalchemy.orm import Session

from src.models import TollFreeDate


class HolidayChecker:
    """Check if a given date is a toll-free holiday"""

    def __init__(self, db: Session):
        self.db = db

    def is_holiday(self, check_date: Optional[date] = None) -> bool:
        """
        Check if given date is a Singapore public holiday (toll-free).

        Args:
            check_date: Date to check (default: today)

        Returns:
            True if holiday, False otherwise
        """
        if check_date is None:
            check_date = date.today()

        holiday = self.db.query(TollFreeDate).filter(
            TollFreeDate.holiday_date == check_date
        ).first()

        return holiday is not None

    def get_holiday_name(self, check_date: Optional[date] = None) -> Optional[str]:
        """
        Get holiday name if date is a holiday.

        Args:
            check_date: Date to check (default: today)

        Returns:
            Holiday name if holiday, None otherwise
        """
        if check_date is None:
            check_date = date.today()

        holiday = self.db.query(TollFreeDate).filter(
            TollFreeDate.holiday_date == check_date
        ).first()

        return holiday.holiday_name if holiday else None

    def is_weekend(self, check_date: Optional[date] = None) -> bool:
        """
        Check if given date is a weekend (Saturday or Sunday).

        Args:
            check_date: Date to check (default: today)

        Returns:
            True if weekend, False otherwise
        """
        if check_date is None:
            check_date = date.today()

        # weekday() returns 0=Monday, 6=Sunday
        return check_date.weekday() in [5, 6]  # Saturday or Sunday

    def get_day_type(self, check_date: Optional[date] = None) -> str:
        """
        Get day type for toll rate lookup.

        Args:
            check_date: Date to check (default: today)

        Returns:
            'Weekdays', 'Saturday', 'Sunday', or 'Holiday'
        """
        if check_date is None:
            check_date = date.today()

        # Check if holiday first
        if self.is_holiday(check_date):
            return "Holiday"

        # Check day of week
        weekday = check_date.weekday()
        if weekday == 5:  # Saturday
            return "Saturday"
        elif weekday == 6:  # Sunday
            return "Sunday"
        else:  # Monday-Friday
            return "Weekdays"
