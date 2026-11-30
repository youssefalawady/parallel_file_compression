import os
import time
from concurrent.futures import ProcessPoolExecutor


def do_task(number):
    time.sleep(1)  # Pretend this is a piece of work
    return f"Task {number} was done by process {os.getpid()}"


if __name__ == "__main__":
    start = time.perf_counter()

    with ProcessPoolExecutor(max_workers=4) as workers:
        results = workers.map(do_task, range(1, 9))

    for result in results:
        print(result)

    print(f"Total time: {time.perf_counter() - start:.2f} seconds")
