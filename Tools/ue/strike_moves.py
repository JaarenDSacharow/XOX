"""Phase 3 move IDs are stable. ID zero means idle. Times are 60 Hz ticks."""
from typing import NamedTuple


class Move(NamedTuple):
    name: str
    startup: int
    active: int
    recovery: int
    cost: int
    damage: int
    reach: int
    links: tuple
    socket: str
    source: str
    peak: int
    finisher: bool = False

    @property
    def length(self):
        return self.startup + self.active + self.recovery

    @property
    def low(self):
        return "Leg" if "foot" in self.socket else "Torso"


moves = {
    1: Move("Jab", 8,3,12,5,6,112,(2,3),"hit_fist_l","LeadJab",26),
    2: Move("Cross",13,3,19,9,13,124,(3,5),"hit_fist_r","CrossPunch",70),
    3: Move("Hook",15,4,21,12,19,98,(),"hit_fist_l","LeadJab",26,True),
    4: Move("LeadKick",18,5,24,13,15,156,(2,),"hit_foot_l","RoundhouseKick",65),
    5: Move("RearKick",23,5,31,19,23,174,(),"hit_foot_r","RoundhouseKickB",66,True),
}


def start_frame(index, low):
    return (index-1)*128 + int(low)*64
