# geni_profile._1850_03_04_savva_fomich_brjukvin_mk_births_7_child Савва Фомич Брюквин
resource "geni_profile" "_1850_03_04_savva_fomich_brjukvin_mk_births_7_child" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Savva"
      middle_name = "Fomich"
      last_name   = "Brjukvin"
    }
    "ru" = {
      first_name  = "Савва"
      middle_name = "Фомич"
      last_name   = "Брюквин"
    }
  }
  birth = {
    date = {
      day   = 4
      month = 3
      year  = 1850
    }
    location = {
      city    = "село Заманиловка"
      county  = "Ротозейский уезд"
      state   = "Глуповская губерния"
      country = "Россия"
    }
  }
  baptism = {
    date = {
      day   = 5
      month = 3
      year  = 1850
    }
    location = {
      city    = "село Заманиловка"
      county  = "Ротозейский уезд"
      state   = "Глуповская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1850:</strong> рождение
        Комментарий из МК:
        >Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина
        EOT
    )
  }
}

# geni_profile._1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1 Савва Кузьмич Чернилкин
resource "geni_profile" "_1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Savva"
      middle_name = "Kuz'mich"
      last_name   = "Chernilkin"
    }
    "ru" = {
      first_name  = "Савва"
      middle_name = "Кузьмич"
      last_name   = "Чернилкин"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1790
      end_circa = true
      end_year  = 1844
    }
  }
  death = {
    date = {
      range = "after"
      day   = 5
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1850:</strong> восприемник на крещении
        Комментарий из МК:
        >Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина
        EOT
    )
  }
}

# geni_profile._1850_03_04_anna_ivanovna_brjukvina_mk_births_7_god_parent_2 Анна Ивановна Брюквина
resource "geni_profile" "_1850_03_04_anna_ivanovna_brjukvina_mk_births_7_god_parent_2" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Anna"
      middle_name = "Ivanovna"
      last_name   = "Brjukvina"
    }
    "ru" = {
      first_name  = "Анна"
      middle_name = "Ивановна"
      last_name   = "Брюквина"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1790
      end_circa = true
      end_year  = 1844
    }
  }
  death = {
    date = {
      range = "after"
      day   = 5
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1850:</strong> восприемник на крещении
        Комментарий из МК:
        >Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина
        EOT
    )
  }
}

resource "geni_document" "birth_of_savva_fomich_7_1850" {
  title       = "Метрическая книга Заманиловка 1850: рождение Савва"
  description = <<-EOT
        Метрическая книга Заманиловка 1850: рождение Савва
        Архив: ГА Глуповской области
        Фонд: 12
        Опись: 3
        Дело: 46
        Лист:
        № записи: 7
    EOT
  text        = <<-EOT
        Метрическая книга Заманиловка 1850: рождение Савва
        Архив: ГА Глуповской области
        Фонд: 12
        Опись: 3
        Дело: 46
        Лист:
        № записи: 7

        Дата рождения: 4.3.1850
        Дата крещения: 5.3.1850
        Ребенок: Савва
        Отец: Фома Лукич Брюквин
        Мать: Агафия Петровна
        Воспреемник 1: Савва Кузьмич Чернилкин
        Воспреемник 2: Анна Ивановна Брюквина

        Комментарий: Имена в МК: Савва; Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ; Анна Иванова Брюквина
    EOT
  date = {
    day   = 4
    month = 3
    year  = 1850
  }
  labels = [
    "Birth",
  ]
  location = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_03_04_savva_fomich_brjukvin_mk_births_7_child.id,
    geni_profile.foma_lukich_brjukvin.id,
    geni_profile.agafija_petrovna_brjukvina.id,
    geni_profile._1850_03_04_savva_kuzmich_chernilkin_mk_births_7_god_parent_1.id,
    geni_profile._1850_03_04_anna_ivanovna_brjukvina_mk_births_7_god_parent_2.id,
  ]
}

