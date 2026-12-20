# geni_profile._1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child Илия Захарович Лежебокин
resource "geni_profile" "_1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Ilija"
      middle_name = "Zaharovich"
      last_name   = "Lezhebokin"
    }
    "ru" = {
      first_name  = "Илия"
      middle_name = "Захарович"
      last_name   = "Лежебокин"
    }
  }
  birth = {
    date = {
      day   = 4
      month = 3
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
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
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> рождение
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1850_03_04_zaharija_trofimovich_lezhebokin_mk_births_3_father Захария Трофимович Лежебокин
resource "geni_profile" "_1850_03_04_zaharija_trofimovich_lezhebokin_mk_births_3_father" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Zaharija"
      middle_name = "Trofimovich"
      last_name   = "Lezhebokin"
    }
    "ru" = {
      first_name  = "Захария"
      middle_name = "Трофимович"
      last_name   = "Лежебокин"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1790
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      circa = true
      day   = 4
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> отец ребенка
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1850_03_04_anisija_ilinichna_lezhebokina_mk_births_3_mother Анисия Ильинична Лежебокина
resource "geni_profile" "_1850_03_04_anisija_ilinichna_lezhebokina_mk_births_3_mother" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Anisija"
      middle_name = "Il'inichna"
      last_name   = "Lezhebokina"
    }
    "ru" = {
      first_name  = "Анисия"
      middle_name = "Ильинична"
      last_name   = "Лежебокина"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1800
      end_circa = true
      end_year  = 1835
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
        <strong>МК Обломовка 1850:</strong> мать ребенка
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "zaharija_trofimovich_lezhebokin_and_anisija_ilinichna_lezhebokina_3_1850" {
  partners = [
    geni_profile._1850_03_04_zaharija_trofimovich_lezhebokin_mk_births_3_father.id,
    geni_profile._1850_03_04_anisija_ilinichna_lezhebokina_mk_births_3_mother.id,
  ]
  children = [
    geni_profile._1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child.id,
  ]
}

# geni_profile._1850_03_04_mihej_andreevich_sonin_mk_births_3_god_parent_1 Михей Андреевич Сонин
resource "geni_profile" "_1850_03_04_mihej_andreevich_sonin_mk_births_3_god_parent_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Mihej"
      middle_name = "Andreevich"
      last_name   = "Sonin"
    }
    "ru" = {
      first_name  = "Михей"
      middle_name = "Андреевич"
      last_name   = "Сонин"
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
        <strong>МК Обломовка 1850:</strong> восприемник на крещении
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1850_03_04_pelagija_ivanovna_sonina_mk_births_3_god_parent_2 Пелагия Ивановна Сонина
resource "geni_profile" "_1850_03_04_pelagija_ivanovna_sonina_mk_births_3_god_parent_2" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Pelagija"
      middle_name = "Ivanovna"
      last_name   = "Sonina"
    }
    "ru" = {
      first_name  = "Пелагия"
      middle_name = "Ивановна"
      last_name   = "Сонина"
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
        <strong>МК Обломовка 1850:</strong> восприемник на крещении
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1850_03_04_foma_ilich_sonin_mk_births_3_rel_1 Фома Ильич Сонин
resource "geni_profile" "_1850_03_04_foma_ilich_sonin_mk_births_3_rel_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Foma"
      middle_name = "Il'ich"
      last_name   = "Sonin"
    }
    "ru" = {
      first_name  = "Фома"
      middle_name = "Ильич"
      last_name   = "Сонин"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> муж восприемника на крещении
        Комментарий из МК:
        >Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "foma_ilich_sonin_and_pelagija_ivanovna_sonina_3_1850" {
  partners = [
    geni_profile._1850_03_04_foma_ilich_sonin_mk_births_3_rel_1.id,
    geni_profile._1850_03_04_pelagija_ivanovna_sonina_mk_births_3_god_parent_2.id,
  ]
}

resource "geni_document" "birth_of_ilija_zaharovich_3_1850" {
  title       = "Метрическая книга Обломовка 1850: рождение Илия"
  description = <<-EOT
        Метрическая книга Обломовка 1850: рождение Илия
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 3
    EOT
  text        = <<-EOT
        Метрическая книга Обломовка 1850: рождение Илия
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 3

        Дата рождения: 4.3.1850
        Дата крещения: 5.3.1850
        Ребенок: Илия
        Отец: Захария Трофимович Лежебокин
        Мать: Анисия Ильинична
        Воспреемник 1: Михей Андреевич Сонин
        Воспреемник 2: Пелагия Ивановна Сонина

        Комментарий: Имена в МК: Илья; Захар Трофимов Лежебокин; Анисья Ильина; Михей Андреев Сонин; Пелагея Ивановна Сонина; Фома Ильич Сонин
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
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child.id,
    geni_profile._1850_03_04_zaharija_trofimovich_lezhebokin_mk_births_3_father.id,
    geni_profile._1850_03_04_anisija_ilinichna_lezhebokina_mk_births_3_mother.id,
    geni_profile._1850_03_04_mihej_andreevich_sonin_mk_births_3_god_parent_1.id,
    geni_profile._1850_03_04_pelagija_ivanovna_sonina_mk_births_3_god_parent_2.id,
    geni_profile._1850_03_04_foma_ilich_sonin_mk_births_3_rel_1.id,
  ]
}

# geni_profile._1850_03_09_agafija_hrapova_mk_births_3_child Агафия Храпова
resource "geni_profile" "_1850_03_09_agafija_hrapova_mk_births_3_child" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Agafija"
      birth_last_name = "Hrapova"
    }
    "ru" = {
      first_name  = "Агафия"
      birth_last_name = "Храпова"
    }
  }
  birth = {
    date = {
      day   = 9
      month = 3
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  baptism = {
    date = {
      day   = 10
      month = 3
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> рождение
        Комментарий из МК:
        >Имена в МК: Агафья; Ульяна Петрова Храпова; Савва Ильин Небывалов; Петр Ильин Храпов
        EOT
    )
  }
}

# geni_profile._1850_03_09_juliana_petrovna_hrapova_mk_births_3_mother Юлиана Петровна Храпова
resource "geni_profile" "_1850_03_09_juliana_petrovna_hrapova_mk_births_3_mother" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Juliana"
      middle_name = "Petrovna"
      last_name   = "Hrapova"
    }
    "ru" = {
      first_name  = "Юлиана"
      middle_name = "Петровна"
      last_name   = "Храпова"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1800
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      day   = 9
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> мать ребенка
        Комментарий из МК:
        >Имена в МК: Агафья; Ульяна Петрова Храпова; Савва Ильин Небывалов; Петр Ильин Храпов
        EOT
    )
  }
}

resource "geni_union" "and_juliana_petrovna_hrapova_3_1850" {
  partners = [
    geni_profile._1850_03_09_juliana_petrovna_hrapova_mk_births_3_mother.id,
  ]
  children = [
    geni_profile._1850_03_09_agafija_hrapova_mk_births_3_child.id,
  ]
}

# geni_profile._1850_03_09_savva_ilich_nebyvalov_mk_births_3_god_parent_1 Савва Ильич Небывалов
resource "geni_profile" "_1850_03_09_savva_ilich_nebyvalov_mk_births_3_god_parent_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Savva"
      middle_name = "Il'ich"
      last_name   = "Nebyvalov"
    }
    "ru" = {
      first_name  = "Савва"
      middle_name = "Ильич"
      last_name   = "Небывалов"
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
      day   = 10
      month = 3
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> восприемник на крещении
        Комментарий из МК:
        >Имена в МК: Агафья; Ульяна Петрова Храпова; Савва Ильин Небывалов; Петр Ильин Храпов
        EOT
    )
  }
}

# geni_profile._1850_03_09_petr_ilich_hrapov_mk_births_3_rel_1 Петр Ильич Храпов
resource "geni_profile" "_1850_03_09_petr_ilich_hrapov_mk_births_3_rel_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Petr"
      middle_name = "Il'ich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Петр"
      middle_name = "Ильич"
      last_name   = "Храпов"
    }
  }
}

resource "geni_union" "petr_ilich_hrapov_and_juliana_petrovna_hrapova_3_1850" {
  partners = [
    geni_profile._1850_03_09_petr_ilich_hrapov_mk_births_3_rel_1.id,
  ]
  children = [
    geni_profile._1850_03_09_juliana_petrovna_hrapova_mk_births_3_mother.id,
  ]
}

resource "geni_document" "birth_of_agafija_3_1850" {
  title       = "Метрическая книга Обломовка 1850: рождение Агафия"
  description = <<-EOT
        Метрическая книга Обломовка 1850: рождение Агафия
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 3
    EOT
  text        = <<-EOT
        Метрическая книга Обломовка 1850: рождение Агафия
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 3

        Дата рождения: 9.3.1850
        Дата крещения: 10.3.1850
        Ребенок: Агафия
        Мать: Юлиана Петровна Храпова
        Воспреемник 1: Савва Ильич Небывалов

        Комментарий: Имена в МК: Агафья; Ульяна Петрова Храпова; Савва Ильин Небывалов; Петр Ильин Храпов
    EOT
  date = {
    day   = 9
    month = 3
    year  = 1850
  }
  labels = [
    "Birth",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_03_09_agafija_hrapova_mk_births_3_child.id,
    geni_profile._1850_03_09_juliana_petrovna_hrapova_mk_births_3_mother.id,
    geni_profile._1850_03_09_savva_ilich_nebyvalov_mk_births_3_god_parent_1.id,
    geni_profile._1850_03_09_petr_ilich_hrapov_mk_births_3_rel_1.id,
  ]
}

# geni_profile._1850_04_02_tit_antipovich_hrapov_mk_births_5_child Тит Антипович Храпов
resource "geni_profile" "_1850_04_02_tit_antipovich_hrapov_mk_births_5_child" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Tit"
      middle_name = "Antipovich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Тит"
      middle_name = "Антипович"
      last_name   = "Храпов"
    }
  }
  birth = {
    date = {
      day   = 2
      month = 4
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  baptism = {
    date = {
      day   = 3
      month = 4
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> рождение
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

# geni_profile._1850_04_02_antipa_savvich_hrapov_mk_births_5_father Антипа Саввич Храпов
resource "geni_profile" "_1850_04_02_antipa_savvich_hrapov_mk_births_5_father" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Antipa"
      middle_name = "Savvich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Антипа"
      middle_name = "Саввич"
      last_name   = "Храпов"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1790
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      circa = true
      day   = 2
      month = 4
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> отец ребенка
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

# geni_profile._1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother Мавра Захаровна Храпова
resource "geni_profile" "_1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Mavra"
      middle_name = "Zaharovna"
      last_name   = "Hrapova"
    }
    "ru" = {
      first_name  = "Мавра"
      middle_name = "Захаровна"
      last_name   = "Храпова"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1800
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      day   = 2
      month = 4
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> мать ребенка
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

resource "geni_union" "antipa_savvich_hrapov_and_mavra_zaharovna_hrapova_5_1850" {
  partners = [
    geni_profile._1850_04_02_antipa_savvich_hrapov_mk_births_5_father.id,
    geni_profile._1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother.id,
  ]
  children = [
    geni_profile._1850_04_02_tit_antipovich_hrapov_mk_births_5_child.id,
  ]
}

resource "geni_document" "birth_of_tit_antipovich_5_1850" {
  title       = "Метрическая книга Обломовка 1850: рождение Тит"
  description = <<-EOT
        Метрическая книга Обломовка 1850: рождение Тит
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 5
    EOT
  text        = <<-EOT
        Метрическая книга Обломовка 1850: рождение Тит
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 5

        Дата рождения: 2.4.1850
        Дата крещения: 3.4.1850
        Ребенок: Тит
        Отец: Антипа Саввич Храпов
        Мать: Мавра Захаровна

        Комментарий: Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
    EOT
  date = {
    day   = 2
    month = 4
    year  = 1850
  }
  labels = [
    "Birth",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_04_02_tit_antipovich_hrapov_mk_births_5_child.id,
    geni_profile._1850_04_02_antipa_savvich_hrapov_mk_births_5_father.id,
    geni_profile._1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother.id,
  ]
}

# geni_profile._1850_04_02_tit_antipovich_hrapov_mk_births_5_child Тит Антипович Храпов
resource "geni_profile" "_1850_04_02_tit_antipovich_hrapov_mk_births_5_child_2" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Tit"
      middle_name = "Antipovich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Тит"
      middle_name = "Антипович"
      last_name   = "Храпов"
    }
  }
  birth = {
    date = {
      day   = 2
      month = 4
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  baptism = {
    date = {
      day   = 3
      month = 4
      year  = 1850
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> рождение
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

# geni_profile._1850_04_02_antipa_savvich_hrapov_mk_births_5_father Антипа Саввич Храпов
resource "geni_profile" "_1850_04_02_antipa_savvich_hrapov_mk_births_5_father_2" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Antipa"
      middle_name = "Savvich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Антипа"
      middle_name = "Саввич"
      last_name   = "Храпов"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1790
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      circa = true
      day   = 2
      month = 4
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> отец ребенка
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

# geni_profile._1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother Мавра Захаровна Храпова
resource "geni_profile" "_1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother_2" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Mavra"
      middle_name = "Zaharovna"
      last_name   = "Hrapova"
    }
    "ru" = {
      first_name  = "Мавра"
      middle_name = "Захаровна"
      last_name   = "Храпова"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1800
      end_circa = true
      end_year  = 1835
    }
  }
  death = {
    date = {
      range = "after"
      day   = 2
      month = 4
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1850:</strong> мать ребенка
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

resource "geni_document" "birth_of_tit_antipovich_5_1850_2" {
  title       = "Метрическая книга Обломовка 1850: рождение Тит"
  description = <<-EOT
        Метрическая книга Обломовка 1850: рождение Тит
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 5
    EOT
  text        = <<-EOT
        Метрическая книга Обломовка 1850: рождение Тит
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 62
        Лист:
        № записи: 5

        Дата рождения: 2.4.1850
        Дата крещения: 3.4.1850
        Ребенок: Тит
        Отец: Антипа Саввич Храпов
        Мать: Мавра Захаровна

        Комментарий: Имена в МК: Тит; Антип Саввин Храпов; Мавра Захарова
    EOT
  date = {
    day   = 2
    month = 4
    year  = 1850
  }
  labels = [
    "Birth",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_04_02_tit_antipovich_hrapov_mk_births_5_child.id,
    geni_profile._1850_04_02_antipa_savvich_hrapov_mk_births_5_father.id,
    geni_profile._1850_04_02_mavra_zaharovna_hrapova_mk_births_5_mother.id,
  ]
}

