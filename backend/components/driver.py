class DriverComponent:
    """
    Driver of a car: the name and the radio.
    """

    @staticmethod
    def first_name(user_name: str) -> str:
        """
        Return the first word of the driver's name.

        Examples:
            ```
            first_name("Name Lastname")    >>> "Name"
            first_name(" SingleName ")      >>> "SingleName"
            first_name("")                  >>> ""
            ```
        Args:
            user_name: Name of the driver (UserName).

        Returns:
            The first name, or an empty string for an empty name.
        """
        names = user_name.split()
        return names[0] if names else ""

    @staticmethod
    def is_radio_transmitting(
        car_idx: int,
        radio_transmit_car_idx: int,
    ) -> bool:
        """
        Return True when the driver of a car is talking on the radio.

        iRacing sends -1 in RadioTransmitCarIdx when nobody is talking.

        Examples:
            ```
            is_radio_transmitting(3, radio_transmit_car_idx=3)        >>> True
            is_radio_transmitting(3, radio_transmit_car_idx=5)        >>> False
            is_radio_transmitting(3, radio_transmit_car_idx=-1)       >>> False  # nobody
            ```
        Args:
            car_idx: Car index of the driver (CarIdx).
            radio_transmit_car_idx: Car index of the driver who is talking
                (RadioTransmitCarIdx).

        Returns:
            True when the car index of the driver is the one talking.
        """
        return radio_transmit_car_idx != -1 and car_idx == radio_transmit_car_idx
