- `verso generate-tf` in a village of `[geni] addresses = "r1"`: a reference to a profile is `local.profile_id["<key>"]`
  (was `geni_profile.p["<key>"].id`), and each resource's `for_each` is `local.all_<type>` (was the `merge` itself).
  Terraform evaluated the `merge` again for every instance, and built the whole `geni_profile.p` for every local that named
  a profile. A hand-written `managed.tf` that names `geni_profile.p["<key>"].id` stays valid. A
  hand-written local of the village may not be named `profile_id` or `all_geni_<type>`. A village migrated by this version
  whose pin goes back to an older one needs `generate-tf` run again in full, and in its `managed.tf` each
  `local.profile_id["<key>"]` written back to `geni_profile.p["<key>"].id` by hand.
