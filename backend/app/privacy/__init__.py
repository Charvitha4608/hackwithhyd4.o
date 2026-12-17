"""privacy.scrub(): removes PINs, OTPs, account/card/Aadhaar numbers and UPI ids before any write."""

from app.privacy.scrub import scrub, scrub_item

__all__ = ["scrub", "scrub_item"]
