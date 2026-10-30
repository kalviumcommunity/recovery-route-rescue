from support import main
from drill import failover, restore
if __name__ == '__main__':
    raise SystemExit(main(dict(failover=failover, restore=restore)))
