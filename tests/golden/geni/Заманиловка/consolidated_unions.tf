# Consolidated union with merged unions:
# - foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850 (partners: foma_lukich_brjukvin, agafija_petrovna_brjukvina; children: _1850_03_04_savva_fomich_brjukvin_mk_births_7_child)
# - foma_lukich_brjukvin_and_agafija_petrovna_m3_1849 (partners: foma_lukich_brjukvin, agafija_petrovna_brjukvina)
resource "geni_union" "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina" {
  partners = [
    geni_profile.foma_lukich_brjukvin.id,
    geni_profile.agafija_petrovna_brjukvina.id,
  ]
  children = [
    geni_profile._1850_03_04_savva_fomich_brjukvin_mk_births_7_child.id,
  ]
  marriage = {
    date = {
      day   = 20
      month = 1
      year  = 1849
    }
    location = {
      city    = "село Заманиловка"
      county  = "Ротозейский уезд"
      state   = "Глуповская губерния"
      country = "Россия"
    }
  }
}

# Consolidated union with merged unions:
# - head_of_family_4_1850 (partners: ignatij_brjukvin; children: _1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member, _1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member)
resource "geni_union" "ignatij_brjukvin" {
  partners = [
    geni_profile.ignatij_brjukvin.id,
  ]
  children = [
    geni_profile._1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member.id,
    geni_profile._1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member.id,
  ]
}

