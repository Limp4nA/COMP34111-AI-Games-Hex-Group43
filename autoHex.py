import argparse
from collections import Counter
import subprocess
import os
import time

# How to run
# python3 autoHex.py -p1 "<agent A>" -p2 "<agent B>" -n 20

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="autoHex",
        description=(
            "Runs n games of Hex. By default, two naive agents will play 10 games. "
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
    player1_endings = Counter()
    player2_endings = Counter()
    games_played = 0
    unfinished_games = []

    for i in range(number):

        if not os.path.exists(os.path.join(log_dir, f'test{i}.log')):
            unfinished_games.append(i)
            continue

        game_player1_moves = 0
        game_player2_moves = 0
        game_player1_time = 0
        game_player2_time = 0
        winner = None
        ending = None

        with open((os.path.join(log_dir, f'test{i}.log')), 'r') as f:
            for line in f:
                items = line.strip().split(",")

                if items[0].isdigit():
                    if items[1] == "A":
                        game_player1_moves += 1
                    elif items[1] == "B":
                        game_player2_moves += 1

                elif items[0] == "A":
                    game_player1_time += int(items[1])

                elif items[0] == "B":
                    game_player2_time += int(items[1])

                elif items[0] == "winner":
                    winner = items[1]
                    ending = items[2]

        if winner != "A" and winner != "B":
            unfinished_games.append(i)
            continue

        games_played += 1
        player1_moves += game_player1_moves
        player2_moves += game_player2_moves
        player1_total_time += game_player1_time
        player2_total_time += game_player2_time
        if winner == "A":
            player1_wins += 1
        else:
            player2_wins += 1

        if ending != "WIN":
            if winner == "A":
                player2_endings[ending] += 1
            else:
                player1_endings[ending] += 1

    if player1_moves != 0:
        player1_avg = player1_total_time / player1_moves / 1000000
    else:
        player1_avg = 0

    if player2_moves != 0:
        player2_avg = player2_total_time / player2_moves / 1000000
    else:
        player2_avg = 0

    if games_played != 0:
        player1_perc = (player1_wins / games_played) * 100
        player2_perc = (player2_wins / games_played) * 100
    else:
        player1_perc = 0
        player2_perc = 0



    with open((os.path.join(log_dir, "results.txt")), "w") as f:
        f.write(f"Games finished: {games_played}\n")
        f.write(f"Games unfinished: {len(unfinished_games)}, games:{unfinished_games}\n")

        f.write(f"Bot A: {args.player1}\n")
        f.write(f"Bot A wins: {player1_wins} ({player1_perc:.1f}%)\n")
        f.write(f"Bot A lost by: {dict(player1_endings)}\n")

        f.write(f"Bot B: {args.player2}\n")
        f.write(f"Bot B wins: {player2_wins} ({player2_perc:.1f}%)\n")
        f.write(f"Bot B lost by: {dict(player2_endings)}\n")

        f.write("Average time per move\n")
        f.write(f"Bot A: {player1_avg:.1f} ms\n")
        f.write(f"Bot B: {player2_avg:.1f} ms\n")

    with open(os.path.join(log_dir, "results.txt")) as f:
        print(f.read())