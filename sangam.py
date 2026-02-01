

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import ceil
from typing import Dict, Optional, List, Set


DATETIME_FMT = "%Y-%m-%d %H:%M"  


def parse_dt(prompt: str) -> datetime:
    """Parse a datetime from user input in a friendly loop."""
    while True:
        raw = input(prompt).strip()
        try:
            return datetime.strptime(raw, DATETIME_FMT)
        except ValueError:
            print(f"❌ Invalid datetime format. Use: {DATETIME_FMT} (e.g., 2025-08-10 14:30)")


def read_nonempty(prompt: str) -> str:
    while True:
        s = input(prompt).strip()
        if s:
            return s
        print("❌ Input cannot be empty.")


def read_choice(prompt: str, choices: List[str]) -> str:
    """Read a choice (case-insensitive) from the provided list."""
    normalized = {c.lower(): c for c in choices}

    print(prompt)
    for c in choices:
        print(f"  - {c}")
    while True:
        val = input("> ").strip().lower()
        if val in normalized:
            return normalized[val]
        print("❌ Invalid choice. Please pick one of the listed options.")



class Vehicle(ABC):
    """Base class for all vehicles."""

    def __init__(self, plate: str):
        self._plate = plate.upper().strip()

    @property
    def plate(self) -> str:
        return self._plate

    @property
    @abstractmethod
    def vehicle_type(self) -> str:
        """Human readable vehicle type."""

    @property
    @abstractmethod
    def rate_key(self) -> str:
        """Key used by pricing strategy."""


class Car(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Car"

    @property
    def rate_key(self) -> str:
        return "car"


class Bike(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Bike"

    @property
    def rate_key(self) -> str:
        return "bike"


class Truck(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Truck"

    @property
    def rate_key(self) -> str:
        return "truck"


def create_vehicle(vehicle_type: str, plate: str) -> Vehicle:
    vehicle_type = vehicle_type.lower()
    if vehicle_type == "car":
        return Car(plate)
    if vehicle_type == "bike":
        return Bike(plate)
    if vehicle_type == "truck":
        return Truck(plate)
    raise ValueError("Unknown vehicle type.")


class Pass(ABC):
    """Abstract base class for all parking passes."""

    def __init__(self, pass_id: str):
        self._pass_id = pass_id.strip().upper()

    @property
    def pass_id(self) -> str:
        return self._pass_id

    @abstractmethod
    def validate(self, now: datetime, vehicle_plate: str) -> bool:
        """Return True if pass can be used right now for this vehicle."""

    @abstractmethod
    def apply(self, fee: float) -> float:
        """Return the updated fee after pass benefit is applied."""


class MonthlyPass(Pass):
    """
    Monthly pass linked to a specific plate.
    If valid, fee becomes 0 for that parking instance.
    """

    def __init__(self, pass_id: str, plate: str, valid_until: datetime):
        super().__init__(pass_id)
        self._plate = plate.strip().upper()
        self._valid_until = valid_until

    @property
    def plate(self) -> str:
        return self._plate

    @property
    def valid_until(self) -> datetime:
        return self._valid_until

    def renew(self, new_valid_until: datetime) -> None:
        self._valid_until = new_valid_until

    def validate(self, now: datetime, vehicle_plate: str) -> bool:
        return vehicle_plate.upper() == self._plate and now <= self._valid_until

    def apply(self, fee: float) -> float:
        return 0.0


class SingleEntryPass(Pass):
    

    def __init__(self, pass_id: str):
        super().__init__(pass_id)
        self._used = False

    @property
    def used(self) -> bool:
        return self._used

    def validate(self, now: datetime, vehicle_plate: str) -> bool:
       
        return not self._used

    def apply(self, fee: float) -> float:
        return 0.0

    def mark_used(self) -> None:
        self._used = True



class PricingStrategy(ABC):
    @abstractmethod
    def calculate_fee(self, vehicle: Vehicle, entry: datetime, exit: datetime) -> float:
        """Calculate total fee for a parking duration."""


class PeakOffPeakWeekendPricing(PricingStrategy):
    

    def __init__(
        self,
        base_hourly_rates: Dict[str, float],
        peak_start: time = time(8, 0),
        peak_end: time = time(18, 0),
        peak_multiplier: float = 1.25,
        weekend_multiplier: float = 1.20,
        minimum_fee: float = 0.0,
    ):
        self._rates = base_hourly_rates
        self._peak_start = peak_start
        self._peak_end = peak_end
        self._peak_multiplier = peak_multiplier
        self._weekend_multiplier = weekend_multiplier
        self._minimum_fee = minimum_fee

    def _is_weekend(self, dt: datetime) -> bool:
       
        return dt.weekday() in (5, 6)

    def _is_peak(self, dt: datetime) -> bool:
        t = dt.time()
        return self._peak_start <= t < self._peak_end

    def calculate_fee(self, vehicle: Vehicle, entry: datetime, exit: datetime) -> float:
        if exit <= entry:
            raise ValueError("Exit time must be after entry time.")

        base_rate = self._rates.get(vehicle.rate_key)
        if base_rate is None:
            raise ValueError(f"No base rate configured for vehicle type: {vehicle.vehicle_type}")

       
        duration = exit - entry
        total_hours = ceil(duration.total_seconds() / 3600.0)

        
        total = 0.0
        current = entry
        for _ in range(total_hours):
            hour_rate = base_rate

            if self._is_peak(current):
                hour_rate *= self._peak_multiplier
            if self._is_weekend(current):
                hour_rate *= self._weekend_multiplier

            total += hour_rate
            current += timedelta(hours=1)

        total = max(total, self._minimum_fee)
        return round(total, 2)



@dataclass
class ParkingTicket:
    vehicle: Vehicle
    entry_time: datetime
    spot_number: int
    exit_time: Optional[datetime] = None
    pass_id_used: Optional[str] = None
    fee_charged: Optional[float] = None


class PassManager:
    def __init__(self):
        self._monthly_by_plate: Dict[str, MonthlyPass] = {}
        self._single_by_id: Dict[str, SingleEntryPass] = {}

    def add_or_update_monthly(self, monthly_pass: MonthlyPass) -> None:
        self._monthly_by_plate[monthly_pass.plate] = monthly_pass

    def get_monthly_for_plate(self, plate: str) -> Optional[MonthlyPass]:
        return self._monthly_by_plate.get(plate.upper())

    def create_single_entry(self, pass_id: str) -> SingleEntryPass:
        pid = pass_id.strip().upper()
        if pid in self._single_by_id:
            raise ValueError("Single entry pass ID already exists.")
        p = SingleEntryPass(pid)
        self._single_by_id[pid] = p
        return p

    def get_single(self, pass_id: str) -> Optional[SingleEntryPass]:
        return self._single_by_id.get(pass_id.strip().upper())

    def list_passes(self) -> None:
        print("\n--- Monthly Passes ---")
        if not self._monthly_by_plate:
            print("  (none)")
        else:
            for plate, mp in self._monthly_by_plate.items():
                print(f"  Plate: {plate} | PassID: {mp.pass_id} | Valid Until: {mp.valid_until.strftime(DATETIME_FMT)}")

        print("\n--- Single Entry Passes ---")
        if not self._single_by_id:
            print("  (none)")
        else:
            for pid, sp in self._single_by_id.items():
                status = "USED" if sp.used else "AVAILABLE"
                print(f"  PassID: {pid} | Status: {status}")
        print()


class ParkingLot:
    def __init__(self, capacity: int, pricing: PricingStrategy, pass_manager: PassManager):
        if capacity <= 0:
            raise ValueError("Capacity must be positive.")
        self._capacity = capacity
        self._pricing = pricing
        self._passes = pass_manager

        self._occupied: Dict[str, ParkingTicket] = {}  # plate -> ticket
        self._available_spots: List[int] = list(range(1, capacity + 1))  # simple allocation
        self._available_set: Set[int] = set(self._available_spots)

    @property
    def capacity(self) -> int:
        return self._capacity

    def available_count(self) -> int:
        return len(self._available_spots)

    def is_full(self) -> bool:
        return self.available_count() == 0

    def check_in(self, vehicle: Vehicle, entry_time: datetime) -> ParkingTicket:
        plate = vehicle.plate
        if plate in self._occupied:
            raise ValueError(f"Vehicle {plate} is already inside the parking lot.")
        if self.is_full():
            raise ValueError("Parking is full. No available spaces.")

        # Allocate the lowest available spot (simple strategy)
        spot = self._available_spots.pop(0)
        self._available_set.remove(spot)

        ticket = ParkingTicket(vehicle=vehicle, entry_time=entry_time, spot_number=spot)
        self._occupied[plate] = ticket
        return ticket

    def check_out(
        self,
        plate: str,
        exit_time: datetime,
        pass_id: Optional[str] = None,
    ) -> ParkingTicket:
        plate = plate.strip().upper()
        ticket = self._occupied.get(plate)
        if not ticket:
            raise ValueError(f"No active parking record found for plate: {plate}")

        if exit_time <= ticket.entry_time:
            raise ValueError("Exit time must be after entry time.")

        base_fee = self._pricing.calculate_fee(ticket.vehicle, ticket.entry_time, exit_time)
        final_fee = base_fee
        used_pass_id = None

        # 1) Monthly pass linked to plate (if valid -> fee 0)
        now = exit_time
        monthly = self._passes.get_monthly_for_plate(plate)
        if monthly and monthly.validate(now, plate):
            final_fee = monthly.apply(base_fee)
            used_pass_id = monthly.pass_id

        # 2) Otherwise, single entry pass (if provided and valid -> fee 0)
        elif pass_id:
            single = self._passes.get_single(pass_id)
            if not single:
                raise ValueError("Provided single entry pass not found.")
            if not single.validate(now, plate):
                raise ValueError("Provided single entry pass is not valid (already used).")
            final_fee = single.apply(base_fee)
            single.mark_used()
            used_pass_id = single.pass_id

        # Update ticket, free spot, remove from occupied
        ticket.exit_time = exit_time
        ticket.pass_id_used = used_pass_id
        ticket.fee_charged = final_fee

        spot = ticket.spot_number
        if spot not in self._available_set:
            # Insert back in sorted order (keeps lowest spot allocation)
            self._available_spots.append(spot)
            self._available_spots.sort()
            self._available_set.add(spot)

        del self._occupied[plate]
        return ticket

    def status(self) -> None:
        print("\n=== Parking Lot Status ===")
        print(f"Capacity: {self._capacity}")
        print(f"Available spaces: {self.available_count()}")
        print(f"Occupied spaces: {len(self._occupied)}")

        if not self._occupied:
            print("No vehicles currently parked.\n")
            return

        print("\nCurrently Parked Vehicles:")
        for plate, t in self._occupied.items():
            print(f"  Plate: {plate} | Type: {t.vehicle.vehicle_type} | Spot: {t.spot_number} | Entry: {t.entry_time.strftime(DATETIME_FMT)}")
        print()


# -----------------------------
# Console App
# -----------------------------
def print_menu() -> None:
    print(
        "\n========= Urban City Parking =========\n"
        "1) Vehicle Entry (Check-in)\n"
        "2) Vehicle Exit (Check-out)\n"
        "3) Add/Renew Monthly Pass\n"
        "4) Create Single Entry Pass\n"
        "5) Show Parking Status\n"
        "6) List Passes\n"
        "0) Exit\n"
    )


def main() -> None:

    pricing = PeakOffPeakWeekendPricing(
        base_hourly_rates={
            "car": 5.00,
            "bike": 3.00,
            "truck": 8.00,
        },
        peak_start=time(8, 0),
        peak_end=time(18, 0),
        peak_multiplier=1.25,
        weekend_multiplier=1.20,
        minimum_fee=0.0,
    )

    pass_manager = PassManager()
    lot = ParkingLot(capacity=300, pricing=pricing, pass_manager=pass_manager)

    while True:
        print_menu()
        choice = input("Choose an option: ").strip()

        try:
            if choice == "1":
                vtype = read_choice("Select vehicle type:", ["Car", "Bike", "Truck"])
                plate = read_nonempty("Enter vehicle plate number: ").upper()
                entry_time = parse_dt(f"Enter entry time ({DATETIME_FMT}): ")

                vehicle = create_vehicle(vtype, plate)
                ticket = lot.check_in(vehicle, entry_time)

                print("\n✅ Check-in successful!")
                print(f"Plate: {ticket.vehicle.plate}")
                print(f"Type: {ticket.vehicle.vehicle_type}")
                print(f"Spot allocated: {ticket.spot_number}")
                print(f"Entry time: {ticket.entry_time.strftime(DATETIME_FMT)}")
                print(f"Available spaces now: {lot.available_count()}")

            elif choice == "2":
                plate = read_nonempty("Enter vehicle plate number: ").upper()
                exit_time = parse_dt(f"Enter exit time ({DATETIME_FMT}): ")

                use_pass = input("Use a single entry pass? (y/n): ").strip().lower()
                pass_id = None
                if use_pass == "y":
                    pass_id = read_nonempty("Enter single entry pass ID: ").upper()

                ticket = lot.check_out(plate=plate, exit_time=exit_time, pass_id=pass_id)

                print("\n✅ Check-out successful!")
                print(f"Plate: {ticket.vehicle.plate}")
                print(f"Type: {ticket.vehicle.vehicle_type}")
                print(f"Spot freed: {ticket.spot_number}")
                print(f"Entry: {ticket.entry_time.strftime(DATETIME_FMT)}")
                print(f"Exit:  {ticket.exit_time.strftime(DATETIME_FMT)}")
                if ticket.pass_id_used:
                    print(f"Pass used: {ticket.pass_id_used}")
                else:
                    print("Pass used: None")
                print(f"Fee charged: ${ticket.fee_charged:.2f}")
                print(f"Available spaces now: {lot.available_count()}")

            elif choice == "3":
                plate = read_nonempty("Enter vehicle plate for monthly pass: ").upper()
                pass_id = read_nonempty("Enter monthly pass ID: ").upper()
                valid_until = parse_dt(f"Enter valid-until datetime ({DATETIME_FMT}): ")

                mp = MonthlyPass(pass_id=pass_id, plate=plate, valid_until=valid_until)
                pass_manager.add_or_update_monthly(mp)

                print("\n✅ Monthly pass added/updated!")
                print(f"Plate: {plate}")
                print(f"PassID: {pass_id}")
                print(f"Valid until: {valid_until.strftime(DATETIME_FMT)}")

            elif choice == "4":
                pass_id = read_nonempty("Create single entry pass ID: ").upper()
                sp = pass_manager.create_single_entry(pass_id)
                print("\n✅ Single entry pass created!")
                print(f"PassID: {sp.pass_id}")
                print("Status: AVAILABLE")

            elif choice == "5":
                lot.status()

            elif choice == "6":
                pass_manager.list_passes()

            elif choice == "0":
                print("Goodbye 👋")
                break

            else:
                print("❌ Invalid menu option. Please choose again.")

        except Exception as e:
            print(f"\n⚠️ Error: {e}")


if __name__ == "__main__":
    main()