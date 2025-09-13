import socket
import json
import threading
import pygame
from PositionClass import *


def create_update_pos_packet(pos: Position) -> str:
    """
    :param pos:
    :return:
    """
    pos_str = pos.__str__()
    return f"""{{"type": "Update",{pos_str[1:-1]}}}"""


def run_game():
    pass



def main():
    p = Position(10,20)
    print(create_update_pos_packet(p))

if __name__ == '__main__':
    main()