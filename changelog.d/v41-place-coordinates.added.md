- A place of `places.toml` takes its coordinates, `lat` and `lon`: both or neither, numbers of degrees within
  their bounds (latitude −90 to 90, longitude −180 to 180), refused otherwise with the file and the place named.
  `verso.core.places` holds them beside the place's body as `Places.coordinates` (a canonical key →
  `Coordinates`), and `Places.coordinates_of` answers for a spelling too; all three are public (`docs/compatibility.md`). No location block carries them: a
  corpus's Terraform, CSVs and records move no byte when it writes them. A library older than this
  one refuses a `places.toml` that writes them: move the pin before the data.
