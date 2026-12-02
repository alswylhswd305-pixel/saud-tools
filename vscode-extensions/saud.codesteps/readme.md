# CodeSteps

Learn Python by writing simple English steps. CodeSteps shows the Python for every step, tells you **why** each line works, and runs the program. No AI, no internet.

## How to use

1. Make a file that ends with `.steps` (or open `examples/first_steps.steps`).
2. Write steps, one per line.
3. Click **Show Python** (top right) to see your steps next to the Python code and a reason for each line.
4. Click **Run** (or press F5) to run it in the terminal.
5. Mistakes show as red lines with a message that tells you how to fix them.

## Steps you can write

| Step | Python |
|---|---|
| `show "Hello"` | `print("Hello")` |
| `set score to 0` | `score = 0` |
| `add 5 to score` / `subtract 1 from score` | `score += 5` / `score -= 1` |
| `multiply score by 2` / `divide score by 2` | `score *= 2` / `score /= 2` |
| `ask "Name? " and save in name` | `name = input("Name? ")` |
| `ask for a number "Age? " and save in age` | `age = float(input("Age? "))` |
| `make an empty list called fruits` | `fruits = []` |
| `put "apple" into fruits` | `fruits.append("apple")` |
| `if age is at least 18` | `if age >= 18:` |
| `otherwise if age is more than 12` | `elif age > 12:` |
| `otherwise` | `else:` |
| `repeat 3 times` | `for _ in range(3):` |
| `repeat while count is less than 10` | `while count < 10:` |
| `for each fruit in fruits` | `for fruit in fruits:` |
| `stop the loop` / `skip to the next round` | `break` / `continue` |
| `note: my comment` | `# my comment` |

Inside values: `plus`, `minus`, `times`, `divided by`, `remainder of a divided by b`, `length of list`, `yes`/`no`.
Inside conditions: `is`, `is not`, `is more than`, `is less than`, `is at least`, `is at most`, `and`, `or`, `not`.

Steps inside an `if`, `otherwise`, `repeat` or `for each` start with 4 spaces, the same as in Python.

## Settings

`codesteps.pythonPath`: the Python command. Empty means `python` on Windows and `python3` elsewhere.

## Notes

- Your `.steps` file is never changed. Run writes the Python to a temporary file.
- Tests: `npm test` (needs Node 18+ and Python 3).
