import chess

#board = chess.Board()
board = chess.Board("1k1r4/pp3pp1/2p1p3/4b3/P3n1P1/8/KPP2PN1/3rBR1R b - - 2 31")
print(board)
print("---------------------------")
move1 = chess.Move.from_uci("b8c7")
board.push(move1)
print(board)
move1_attackers = board.attackers(chess.WHITE, chess.D1)
print ("~~~~~~~~~~~~~~~~~~~~~~~~~~~")
print(move1_attackers)
print("-----------------------------")
move2 = chess.Move.from_uci("e1a5")
board.push(move2)
move2_attackers = board.attackers(chess.WHITE, chess.D1)
print(board.is_check())
print ("~~~~~~~~~~~~~~~~~~~~~~~~~~~")
print(move2_attackers)


