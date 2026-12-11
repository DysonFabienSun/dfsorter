import sys

from dfsorter.startup_error import LiveBuildError, show_startup_error

try:
    from dfsorter.ui import main
except LiveBuildError as error:
    show_startup_error(str(error))
    sys.exit(1)

if __name__ == "__main__":
    sys.exit(main())
