- `verso generate-tf` in a village of `[geni] addresses = "r1"`: a reference to a profile is `local.profile_id["<key>"]`
  (was `geni_profile.p["<key>"].id`), and each resource's `for_each` is `local.all_<type>` (was the `merge` itself).
  Terraform evaluated the `merge` again for every instance, and built the whole `geni_profile.p` for every local that named
  a profile. A hand-written `managed.tf` that names `geni_profile.p["<key>"].id` stays valid.
