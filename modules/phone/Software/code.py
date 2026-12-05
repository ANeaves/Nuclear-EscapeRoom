"""Main Phone Puzzle Code"""
try:
    from typing import Literal
except ImportError:
    pass

import board
import asyncio
from digitalio import DigitalInOut, Direction, Pull
import random

from core.puzzle import Puzzle
from core.StateMachine import StateMachine
from Phonebook import Phonebook
import PhoneHandler
from rgb1602 import Screen
from busio import I2C



# Puzzle Pins
led_green = board.GP3
led_red = board.GP2
submit = board.GP1

# Phone Pins
enable = board.GP13
pulse = board.GP14
handset = board.GP0
audio = board.A0

# Puzzle Input/Output Pins
# NOTE: Counter pin 0 is not used and permanantly tied to GND
# declared as an unused pin here for completeness.
counter = [board.GP11, board.GP16, board.GP17, board.GP18, board.GP19, board.GP20, board.GP21, board.GP22, board.GP27, board.GP28]
select = [board.GP6, board.GP7, board.GP8, board.GP9, board.GP10]
screen_scl = board.GP5
screen_sda = board.GP4


class PhonePuzzle(Puzzle, StateMachine):

    def __init__(self):
        """Initialise the Phone Puzzle Class"""
        # Setup base class
        super().__init__("phone", (led_green, led_red), submit)
        # Setup Phone state machine
        self.phone = PhoneHandler.PhoneHandler(enable, pulse, handset, audio)

        # Setup Screen I2C
        i2c = I2C(screen_scl, screen_sda)
        self.screen = Screen(i2c)
        self.screen.update("Initialising...")

        # Setup Puzzle
        self.display_code = ""
        """The Code to display on the screen as a hint to the solution"""
        self.solution_code = 0
        """The Correct code to input on the dials to solve the puzzle"""
        self.counters = [DigitalInOut(count_pin) for count_pin in counter if count_pin]
        for count in self.counters:
            count.direction = Direction.INPUT
            count.pull = Pull.UP
        self.count_selectors = [DigitalInOut(select_pin) for select_pin in select]
        for selector in self.count_selectors:
            selector.direction = Direction.OUTPUT
            selector.value = True

    def gen_solution(self):
        print("Generating Solution")
        self.solution_code = 0
        while self.solution_code == 0:
            select_number = random.choice(list(Phonebook.values()))
            self.solution_code = select_number.code
        self.display_code = random.choice(select_number.network)

    def check_solution(self) -> bool:
        # Read the input from the dials
        #TODO: Soldering on dial is fragile. add some sort of check that if a single dial reads 0 instead of target, it might be due to that, so pass anyway?
        print("Checking Phone Solution")
        read = 0
        for index, selector in enumerate(self.count_selectors):
            self.count_selectors[0].value = True
            self.count_selectors[1].value = True
            self.count_selectors[2].value = True
            self.count_selectors[3].value = True
            self.count_selectors[4].value = True
            
            selector.value = False
            count_vals = [not count.value for count in self.counters]

            true_pins = [i for i, x in enumerate(count_vals) if x]
            if len(true_pins) > 1:
                print(f"Read {len(true_pins)} connected dial values, which is invalid")
                return False
            else:
                read += (true_pins[0] if true_pins else 0) * pow(10, index)

        print(f"Input: {read}, expected: {self.solution_code}")
        return read == self.solution_code

    def go_to_state(self, state_name: Literal["init", "run", "win", "loss", "reset"]):
        if state_name == "run" and self.phone.state and self.phone.state.name == "init":
            self.phone.go_to_state("idle")
        if state_name == "reset":
            self.phone.go_to_state("init")
        return super().go_to_state(state_name)

    def update(self):
        old_state: PhoneHandler.PHONE_STATE = getattr(self.phone.state, "name", "idle")
        old_number = self.phone.dialed_number
        super().update()
        self.phone.update()
        new_state: PhoneHandler.PHONE_STATE = getattr(self.phone.state, "name", "idle")
        self.update_screen(old_state, new_state, old_number, self.phone.dialed_number)
        # return super().update()

    def update_screen(self, old_state: PhoneHandler.PHONE_STATE = "idle", state: PhoneHandler.PHONE_STATE = "idle", old_num: str = "", num: str = ""):

        if state == "dialing" and old_num != num:
            if len(num):
                area, rest = num[:5], num[5:]
                if len(rest) > 3:
                    rest = " ".join([rest[:3], rest[3:]])
                num = " ".join([area, rest])
            self.screen.set_css_color("white")
            self.screen.update("Dialing...", num)
            return
        elif state != old_state:
            # Check for state change because just updating the screen every time causes flickering
            if state == "init":
                self.screen.set_css_color("white")
                self.screen.update("Initialising...")
            if state == "idle":
                self.screen.set_css_color("white")
                self.screen.update("Handset Network Code:", self.display_code)
                return
            elif state == "dialing":
                # Handled Above with number checking
                return
            elif state == "connected":
                self.screen.set_css_color("green")
                self.screen.update("Connected!")
                return
            elif state == "disconnected":
                self.screen.set_css_color("red")
                self.screen.update("Disconnected...")
                return
            elif state == "invalid":
                self.screen.set_css_color("orange")
                self.screen.update("Invalid Number")
                return


puzzle = PhonePuzzle()
while True:
    puzzle.update()

