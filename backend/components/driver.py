class DriverComponent:
    """
    Driver of a car: the name and the radio.
    """

    @staticmethod
    def first_name(user_name: str) -> str:
        """Return the first word of the driver's name, "" for an empty name."""
        names = user_name.split()
        return names[0] if names else ""

    @staticmethod
    def is_radio_transmitting(
        car_idx: int,
        radio_transmit_car_idx: int,
    ) -> bool:
        """
        Return True if the driver of a car is talking on the radio.

        iRacing sends -1 in RadioTransmitCarIdx when nobody is talking.
        """
        return radio_transmit_car_idx != -1 and car_idx == radio_transmit_car_idx
