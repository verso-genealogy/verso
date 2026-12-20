# Consolidated profile with merged profiles:
# - _1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride
# - _1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother
# geni_profile.agafija_petrovna_brjukvina Агафия Петровна Брюквина
resource "geni_profile" "agafija_petrovna_brjukvina" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Agafija"
      middle_name = "Petrovna"
      last_name   = "Brjukvina"
      birth_last_name = "Chernilkina"
    }
    "ru" = {
      first_name  = "Агафия"
      middle_name = "Петровна"
      last_name   = "Брюквина"
      birth_last_name = "Чернилкина"
    }
  }
  birth = {
    date = {
      circa = true
      year  = 1830
    }
  }
  death = {
    date = {
      range = "after"
      day   = 4
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1849:</strong> невеста
        Возраст: 19 лет
        Комментарий из МК:
        >Имена в МК: Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ

        <strong>МК Заманиловка 1850:</strong> мать ребенка
        Комментарий из МК:
        >Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина

        EOT
    )
  }
}

# Consolidated profile with merged profiles:
# - _1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom
# - _1850_03_04_foma_lukich_brjukvin_mk_births_7_father
# geni_profile.foma_lukich_brjukvin Фома Лукич Брюквин
resource "geni_profile" "foma_lukich_brjukvin" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Foma"
      middle_name = "Lukich"
      last_name   = "Brjukvin"
      nicknames   = ["Brjukvin'"]
    }
    "ru" = {
      first_name  = "Фома"
      middle_name = "Лукич"
      last_name   = "Брюквин"
      nicknames   = ["Брюквинъ"]
    }
  }
  current_residence = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1827
    }
  }
  death = {
    date = {
      range = "after"
      year  = 1890
    }
  }
  projects = [data.geni_project.zamanilovka.id]
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1849:</strong> жених
        Возраст: 22 года
        Комментарий из МК:
        >Имена в МК: Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ

        <strong>МК Заманиловка 1850:</strong> отец ребенка
        Комментарий из МК:
        >Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина

        Из записок семьи.
        EOT
    )
  }
}

# Consolidated profile with merged profiles:
# - _1850_00_00_unknown_rs_4_not_recorded_head_of_family
# geni_profile.ignatij_brjukvin Игнатий
resource "geni_profile" "ignatij_brjukvin" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Ignatiy"
    }
    "ru" = {
      first_name  = "Игнатий"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>РС Заманиловка 1850:</strong> семья 4, глава семьи (явно не указан)
        EOT
    )
  }
}

