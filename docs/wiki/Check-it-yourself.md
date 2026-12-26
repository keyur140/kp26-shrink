# Check it yourself

*You do not have to trust these pages. Here is how to check the main claims yourself. The first part needs only a browser.*

## In the browser, nothing to install

1. Open [the app](https://keyur140.github.io/kp26-shrink/).
2. Press **Exact · identical**, then **＋ Add to library**, and pick any file.
3. Press **Verify all seals**. The app checks every hash and the Merkle root again and tells you the result.
4. Open the card of your file and press **Download file**. The app works out the SHA-256 of the file it gives back and compares it with the original's. It only hands the file over when the two are equal.
5. In About, press **Run self-test / diagnostics** to see what your browser can do.

To see that nothing is sent away: open your browser's developer tools, look at the network tab, and add a file. The only requests are for the app's own files.

## With Python

You need Python 3.10 or newer, and the tools `ffmpeg`, `zstd` and `xz`. The tests of the app also need Node.js. Without it they are skipped.

```bash
git clone https://github.com/keyur140/kp26-shrink
cd kp26-shrink
pip install -r requirements.txt
python3 -m unittest discover -s tests      # 222 tests
```

### 1. Exact gives back the same file

Use any file of your own that is not tiny. A photo is fine.

```bash
python3 kp26shrink.py pack photo.jpg --mode exact -o photo.kp26
python3 kp26shrink.py unpack photo.kp26 -o back.jpg
sha256sum photo.jpg back.jpg               # the two values must be equal
```

### 2. Two programs check the seal

```bash
python3 kp26shrink.py verify photo.kp26    # the engine
python3 kp26verify.py photo.kp26           # the second checker, which shares no code with it
```

### 3. One changed bit is noticed

```bash
python3 - <<'PY'
data = bytearray(open("photo.kp26", "rb").read())
data[len(data) // 2] ^= 1                  # flip one bit in the middle
open("broken.kp26", "wb").write(data)
PY
python3 kp26verify.py broken.kp26          # must say REFUSED
python3 kp26shrink.py unpack broken.kp26   # must refuse too, and write nothing
```

### 4. Look inside

```bash
unzip -l photo.kp26                        # the entries of the container
python3 kp26shrink.py info photo.kp26      # the contract and every candidate that was tried
```

### 5. A smaller version says what it is

```bash
python3 kp26shrink.py try photo.jpg        # every candidate with its size and quality, nothing is kept
python3 kp26shrink.py pack photo.jpg -o small.kp26
python3 kp26shrink.py info small.kp26      # "exact_reconstruction": false, and the measured quality
```

## Check the repository itself

```bash
python3 tools/sums.py --check              # every file against SHA256SUMS.txt
python3 tools/check_numbers.py             # every number on the pages against the saved results
python3 tools/build_app.py --check         # the app on the website is the app in the source
```

GitHub runs these three on every change, together with the tests: [tests](https://github.com/keyur140/kp26-shrink/actions/workflows/tests.yml).

## Check the live app against its list

The app's website publishes a list with the SHA-256 of the nine files of the app's page. You can compare it with what the website really serves, and with the repository:

```bash
base=https://keyur140.github.io/kp26-shrink
curl -s $base/version.json                 # the list
curl -s $base/app.js | sha256sum           # must equal "app.js" in the list
sha256sum docs/app.js                      # the same file in the repository
curl -s $base/sw.js | sha256sum            # the part that does the checking is not in the list:
sha256sum docs/sw.js                       # compare it with the repository
```

## Run the benchmark again

```bash
python3 tools/rerun_benchmark.py
```

It runs benchmark v1 in a temporary folder, changes nothing in the repository, and prints which rows match the saved results. Rows that use ffmpeg can differ when your version of a codec is another one. On a second machine, 8 of 14 rows gave the same size and 14 of 14 chose the same strategy ([what was found](Benchmarks-and-Evidence#the-same-run-on-a-second-machine)). More detail: [REPRODUCE.md](https://github.com/keyur140/kp26-shrink/blob/main/REPRODUCE.md).

## Tell us what you got

A result that does not match is as welcome as one that does. Please use the [reproduction form](https://github.com/keyur140/kp26-shrink/issues/new?template=reproduction.yml). Nobody outside the lab has repeated these checks yet, so yours would be the first.
