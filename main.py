"""
WinCleaner — Windows 11 System Cleaner

Run:
    python main.py
    python -m wincleaner

For full access, run as Administrator.
"""

from wincleaner.ui import WinCleaner


def main():
    app = WinCleaner()
    app.mainloop()


if __name__ == "__main__":
    main()
