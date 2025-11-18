#!/usr/bin/python
"""
Advanced Battleship Bot using Probability Density Targeting

Strategy:
1. Calculate probability density for each cell based on remaining ships
2. Track ship sizes and update probabilities as ships are sunk
3. Smart hunting mode when hits are found
4. Adaptive targeting based on game state
"""
import sys
import random


class BattleshipBot:
    # Standard Battleship ship sizes
    SHIP_SIZES = [5, 4, 3, 3, 2]
    GRID_SIZE = 10

    def __init__(self, shot_grid):
        self.grid = shot_grid
        self.remaining_ships = list(self.SHIP_SIZES)
        self.hits = []
        self.potential_targets = []
        self._analyze_grid()

    def _analyze_grid(self):
        """Analyze the current grid state to find hits and infer sunk ships"""
        self.hits = []
        hit_groups = []

        # Find all hits
        for i, state in enumerate(self.grid):
            if state == "1":
                self.hits.append(i)

        # Group consecutive hits to infer sunk ships
        if self.hits:
            self._infer_sunk_ships()

    def _infer_sunk_ships(self):
        """
        Infer which ships have been sunk based on consecutive hit patterns.
        This is approximate - we look for isolated groups of consecutive hits.
        """
        visited = set()
        groups = []

        for hit in self.hits:
            if hit in visited:
                continue

            group = self._get_connected_hits(hit, visited)
            if len(group) >= 2:
                groups.append(sorted(group))

        # Check if groups form complete ships (all surrounded by misses or edges)
        for group in groups:
            if self._is_ship_sunk(group):
                ship_size = len(group)
                if ship_size in self.remaining_ships:
                    self.remaining_ships.remove(ship_size)

    def _get_connected_hits(self, start, visited):
        """Get all hits connected to the start position"""
        group = []
        stack = [start]

        while stack:
            pos = stack.pop()
            if pos in visited:
                continue

            if self.grid[pos] == "1":
                visited.add(pos)
                group.append(pos)

                # Check all four directions
                for next_pos in [self._up(pos), self._down(pos),
                               self._left(pos), self._right(pos)]:
                    if next_pos is not False and next_pos not in visited:
                        stack.append(next_pos)

        return group

    def _is_ship_sunk(self, group):
        """Check if a group of hits represents a sunk ship (surrounded by misses)"""
        # Check if all positions around the group are either misses, out of bounds, or part of the group
        group_set = set(group)

        for pos in group:
            for direction in [self._up, self._down, self._left, self._right]:
                next_pos = direction(pos)
                if next_pos is not False and next_pos not in group_set:
                    if self.grid[next_pos] == "0":  # Unknown cell adjacent to hit
                        return False

        return True

    def _row(self, i):
        """Get the row number (0-9) for index i"""
        return i // 10

    def _col(self, i):
        """Get the column number (0-9) for index i"""
        return i % 10

    def _up(self, i):
        """Return index above i, or False if out of bounds"""
        if i < 10:
            return False
        return i - 10

    def _down(self, i):
        """Return index below i, or False if out of bounds"""
        if i >= 90:
            return False
        return i + 10

    def _left(self, i):
        """Return index left of i, or False if out of bounds"""
        if i % 10 == 0:
            return False
        return i - 1

    def _right(self, i):
        """Return index right of i, or False if out of bounds"""
        if i % 10 == 9:
            return False
        return i + 1

    def _can_place_ship(self, start, size, direction):
        """Check if a ship of given size can be placed starting at position in direction"""
        positions = []
        pos = start

        for _ in range(size):
            if pos is False or pos >= 100:
                return False, []

            # Can't place on known misses
            if self.grid[pos] == "-1":
                return False, []

            positions.append(pos)

            if direction == "horizontal":
                pos = self._right(pos)
            else:  # vertical
                pos = self._down(pos)

        return True, positions

    def calculate_probability_density(self):
        """
        Calculate probability density for each cell based on how many ways
        ships can be placed through it.
        """
        density = [0] * 100

        for ship_size in self.remaining_ships:
            # Try horizontal placements
            for row in range(self.GRID_SIZE):
                for col in range(self.GRID_SIZE - ship_size + 1):
                    start = row * 10 + col
                    can_place, positions = self._can_place_ship(start, ship_size, "horizontal")

                    if can_place:
                        # Check if placement includes any hits (makes it more likely)
                        hit_count = sum(1 for p in positions if self.grid[p] == "1")
                        weight = 1 + hit_count * 2  # Boost probability near hits

                        for p in positions:
                            if self.grid[p] == "0":  # Only count unshot cells
                                density[p] += weight

            # Try vertical placements
            for col in range(self.GRID_SIZE):
                for row in range(self.GRID_SIZE - ship_size + 1):
                    start = row * 10 + col
                    can_place, positions = self._can_place_ship(start, ship_size, "vertical")

                    if can_place:
                        hit_count = sum(1 for p in positions if self.grid[p] == "1")
                        weight = 1 + hit_count * 2

                        for p in positions:
                            if self.grid[p] == "0":
                                density[p] += weight

        return density

    def get_hunt_mode_targets(self):
        """
        When we have hits, find the best cells to target to continue/sink ships.
        Returns a list of high-priority target cells.
        """
        targets = set()

        for hit in self.hits:
            # Check all four directions from each hit
            for direction in [self._up, self._down, self._left, self._right]:
                pos = direction(hit)
                if pos is not False and self.grid[pos] == "0":
                    targets.add(pos)

        return list(targets)

    def choose_target(self):
        """Choose the best target cell based on probability density"""
        density = self.calculate_probability_density()

        # If we have active hits, prioritize hunt mode
        hunt_targets = self.get_hunt_mode_targets()

        if hunt_targets:
            # Among hunt targets, choose the one with highest probability
            best_target = max(hunt_targets, key=lambda x: density[x])
            return best_target

        # Otherwise, shoot at the highest probability cell
        max_prob = max(density)
        if max_prob == 0:
            # Fallback: random unshot cell
            available = [i for i, state in enumerate(self.grid) if state == "0"]
            return random.choice(available) if available else None

        # Get all cells with max probability
        best_cells = [i for i, prob in enumerate(density) if prob == max_prob and self.grid[i] == "0"]

        # Among equal probability cells, prefer center positions (ships more likely there)
        def center_distance(i):
            row, col = self._row(i), self._col(i)
            return abs(row - 4.5) + abs(col - 4.5)

        return min(best_cells, key=center_distance)


def main(shot_grid=None):
    if not shot_grid:
        shot_grid = []
    if len(sys.argv) > 1:
        shot_grid = sys.argv[1]

    if shot_grid:
        shot_grid = shot_grid.split(',')
    else:
        # Initialize empty grid
        shot_grid = ["0"] * 100

    bot = BattleshipBot(shot_grid)
    target = bot.choose_target()

    if target is None:
        target = 0  # Fallback

    sys.stdout.write(str(target))
    return str(target)


if __name__ == "__main__":
    main()
