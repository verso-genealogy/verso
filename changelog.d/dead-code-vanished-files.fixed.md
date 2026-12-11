- `verso dead-code` (DEAD001, DEAD002) passes over a `.py` file removed between listing the tree and reading
  it — another pytest-xdist worker's temporary file — instead of crashing on `FileNotFoundError`; any other
  error reading a file still fails the scan.
