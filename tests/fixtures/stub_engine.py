"""Minimal UCI engine: searches until stopped and always suggests the first legal move."""

import sys

import chess

board = chess.Board()
for line in sys.stdin:
    words = line.split()
    command = words[0] if words else ""
    if command == "uci":
        print("id name Stub\noption name MultiPV type spin default 1 min 1 max 9\nuciok")
    elif command == "isready":
        print("readyok")
    elif command == "position":
        board = chess.Board(" ".join(words[2:8])) if words[1] == "fen" else chess.Board()
        if "moves" in words:
            for uci in words[words.index("moves") + 1 :]:
                board.push_uci(uci)
    elif command == "go":
        if "--crash" in sys.argv:
            sys.exit(3)
        move = next(iter(board.legal_moves))
        print(f"info depth 7 multipv 1 score cp 130 pv {move.uci()}")
    elif command == "stop":
        print(f"bestmove {next(iter(board.legal_moves)).uci()}")
    elif command == "quit":
        break
    sys.stdout.flush()
