import heapq
from src.Colour import Colour

N = 11
EMPTY = 0
RED = 1
BLUE = 2

NO_PATH = 10000

def to_grid(board):
    """Creates the current state of the board as a list of lists."""
    grid = []
    for _ in range(N):
        grid.append([EMPTY] * N)

    # visits every cell and writes 1 for red stone and 2 for blue stone
    for x in range(N):
        for y in range(N):
            colour = board.tiles[x][y].colour
            if colour == Colour.RED:
                grid[x][y] = RED
            elif colour == Colour.BLUE:
                grid[x][y] = BLUE
    return grid

def empty_cells(grid):
    """Creates a list with all empty cells, which are our legal moves."""
    empty = []
    for x in range(N):
        for y in range(N):
            if grid[x][y] == EMPTY:
                empty.append((x, y))

    return empty

def neighbours(x, y):
    """Returns a list of all neighbouring cells."""
    result = []
    directions = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0)]

    for dx, dy in directions:
        nx = x + dx
        ny = y + dy
        if 0 <= nx < N and 0 <= ny < N:
            result.append((nx, ny))
    return result

def has_won(grid, player):
    """Checks if someone has connected the edges."""
    starting_positions = []
    stack = []

    for i in range(N):
        if player == RED:
            starting_positions.append((0, i))
        else:
            starting_positions.append((i, 0))

    for x, y in starting_positions:
        if grid[x][y] == player:
            stack.append((x, y))

    seen = set(stack)

    while stack:
        x, y = stack.pop()
        if (player == RED and x == N - 1) or (player == BLUE and y == N - 1):
            return True

        for nx, ny in neighbours(x, y):
            if (nx, ny) not in seen:
                if grid[nx][ny] == player:
                    seen.add((nx, ny))
                    stack.append((nx, ny))

    return False # no one has won


# Evaluation method
def shortest_path(grid, player):
    """Find the minimum amount of stones needed to connect edges."""
    positions = [] # positions to check
    for i in range(N):
        if player == RED:
            x, y = 0, i
        else:
            x, y = i, 0

        if grid[x][y] == player: # if players stone costs 0
            heapq.heappush(positions, (0, x, y))
        elif grid[x][y] == EMPTY: # if empty costs 1
            heapq.heappush(positions, (1, x, y))

    visited = set() # visited positions

    while positions:
        distance, x, y = heapq.heappop(positions) # get the cheapest position
        if (x, y) not in visited: # skip if visited
            visited.add((x, y))

            if (player == RED and x == N - 1) or (player == BLUE and y == N - 1):
                return distance

            for nx, ny in neighbours(x, y):
                cell = grid[nx][ny]

                if ((nx, ny) not in visited) and (cell == EMPTY or cell == player):
                    if cell == EMPTY:
                        new_distance = distance + 1
                    else:
                        new_distance = distance

                    heapq.heappush(positions, (new_distance, nx, ny))

    return NO_PATH

def shortest_path_score(grid, player):
    """Compare players path with opponents path"""
    p_distance = shortest_path(grid, player)
    opp_distance = shortest_path(grid, 3 - player)
    return opp_distance - p_distance
