"""Copy the board without its copper pours, so a layer plot shows the traces. Run with KiCad's python."""
import sys
import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
zones = list(board.Zones())
for z in zones:
    board.Remove(z)
pcbnew.SaveBoard(sys.argv[2], board)
print("removed", len(zones), "zones")
