import argparse
import sys
import subprocess
import os
import time

# How to run
# python3 autoHex.py -p1 "<agent A>" -p2 "<agent B>" -n 20

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="autoHex",
        description=(
            "Run 10 games of Hex. By default, two naive agents will play. "
        ),
    )
    parser.add_argument(
        "-p1",
        "--player1",
        default="agents.DefaultAgents.NaiveAgent NaiveAgent",
        type=str,
        help="Specify the player 1 agent, format: agents.GroupX.AgentFile AgentClassName .e.g. agents.Group0.NaiveAgent NaiveAgent",
    )
    parser.add_argument(
        "-p2",
        "--player2",
        default="agents.DefaultAgents.NaiveAgent NaiveAgent",
        type=str,
        help="Specify the player 2 agent, format: agents.GroupX.AgentFile AgentClassName .e.g. agents.Group0.NaiveAgent NaiveAgent",
    )

    parser.add_argument(
        "-n",
        type=int,
        default=10,
        help=(
            "Number of games you want agents to play "

        ),
    )

    args = parser.parse_args()
    number = args.n

    timestamp = time.strftime("%Y%m%d-%H%M%S")

    run_name = f"{timestamp}"
    log_dir = os.path.join("logs", run_name)
    os.makedirs(log_dir)

    print(f"Saving to {log_dir}")

    for i in range(number):
        if i % 2 == 0:
            command = ['python3', 'Hex.py', '-p1', args.player1, '-p1Name', 'A'
                    , '-p2', args.player2, '-p2Name', 'B', '-l', os.path.join(log_dir, f'test{i}.log')]
        else:
            command = ['python3', 'Hex.py', '-p1', args.player2, '-p1Name', 'B'
                , '-p2', args.player1, '-p2Name', 'A', '-l', os.path.join(log_dir, f'test{i}.log')]

        try:
            subprocess.run(command, capture_output=True, text=True, timeout=6000)
        except subprocess.TimeoutExpired:
            print(f"Game {i} Timed out")
            continue

    player1_wins = 0
    player2_wins = 0
    player1_moves = 0
    player2_moves = 0
    player1_total_time = 0
    player2_total_time = 0
    games_played = 0

    for i in range(number):
        if not os.path.exists(os.path.join(log_dir, f'test{i}.log')):
            continue
        with open((os.path.join(log_dir, f'test{i}.log')), 'r') as f:
            for line in f:
                items = line.strip().split(",")
                if items[0].isdigit():
                    if items[1] == "A":
                        player1_moves += 1
                    elif items[1] == "B":
                        player2_moves += 1

                elif items[0] == "A":
                    player1_total_time += int(items[1])

                elif items[0] == "B":
                    player2_total_time += int(items[1])

                elif items[0] == "winner":
                    if items[1] == "A":
                        player1_wins += 1
                        games_played += 1
                    elif items[1] == "B":
                        player2_wins += 1
                        games_played += 1
    if player1_moves != 0:
        player1_avg = player1_total_time / player1_moves / 1000000000

    if player2_moves != 0:
        player2_avg = player2_total_time / player2_moves / 1000000000

    if games_played != 0:
        player1_perc = (player1_wins / games_played) * 100
        player2_perc = (player2_wins / games_played) * 100
    else:
        player1_perc = 0
        player2_perc = 0



    with open((os.path.join(log_dir, "results.txt")), "w") as f:
        f.write(f"Number of games played: {number}\n")
        f.write(f"Player 1: {args.player1}\n")
        f.write(f"Player 1 wins: {player1_wins}\n")
        f.write(f"Player 1 win rate: {player1_perc}\n")
        f.write(f"Player 2: {args.player2}\n")
        f.write(f"Player 2 wins: {player2_wins}\n")
        f.write(f"Player 2 win rate: {player2_perc}\n")
        f.write("Average time per move\n")
        f.write(f"Player 1: {player1_avg} seconds\n")
        f.write(f"Player 2: {player2_avg} seconds\n")

