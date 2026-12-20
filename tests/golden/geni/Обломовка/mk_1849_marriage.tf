# geni_profile._1849_01_16_zaharija_trofimovich_lezhebokin_mk_marriages_8_groom Захария Трофимович Лежебокин
resource "geni_profile" "_1849_01_16_zaharija_trofimovich_lezhebokin_mk_marriages_8_groom" {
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
      circa = true
      year  = 1825
    }
  }
  death = {
    date = {
      range = "after"
      day   = 16
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> жених
        Возраст: 24 года
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride Анисия Ильинична Лежебокина
resource "geni_profile" "_1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride" {
  gender = "female"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Anisija"
      middle_name = "Il'inichna"
      last_name   = "Lezhebokina"
      birth_last_name = "Vorchunova"
    }
    "ru" = {
      first_name  = "Анисия"
      middle_name = "Ильинична"
      last_name   = "Лежебокина"
      birth_last_name = "Ворчунова"
    }
  }
  birth = {
    date = {
      circa = true
      year  = 1823
    }
  }
  death = {
    date = {
      range = "after"
      day   = 16
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> невеста
        Возраст: 26 лет
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "zaharija_trofimovich_lezhebokin_and_anisija_ilinichna_vorchunova_m8_1849" {
  partners = [
    geni_profile._1849_01_16_zaharija_trofimovich_lezhebokin_mk_marriages_8_groom.id,
    geni_profile._1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride.id,
  ]
  marriage = {
    date = {
      day   = 16
      month = 1
      year  = 1849
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
}

# geni_profile._1849_01_16_trofim_lukich_lezhebokin_mk_marriages_8_groom_father Трофим Лукич Лежебокин
resource "geni_profile" "_1849_01_16_trofim_lukich_lezhebokin_mk_marriages_8_groom_father" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Trofim"
      middle_name = "Lukich"
      last_name   = "Lezhebokin"
    }
    "ru" = {
      first_name  = "Трофим"
      middle_name = "Лукич"
      last_name   = "Лежебокин"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1765
      end_circa = true
      end_year  = 1810
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> отец жениха
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "trofim_lukich_lezhebokin_and_zaharija_trofimovich_lezhebokin_m8_1849_bf" {
  partners = [
    geni_profile._1849_01_16_trofim_lukich_lezhebokin_mk_marriages_8_groom_father.id,
  ]
  children = [
    geni_profile._1849_01_16_zaharija_trofimovich_lezhebokin_mk_marriages_8_groom.id,
  ]
}

# geni_profile._1849_01_16_ilija_petrovich_vorchunov_mk_marriages_8_bride_relative Илия Петрович Ворчунов
resource "geni_profile" "_1849_01_16_ilija_petrovich_vorchunov_mk_marriages_8_bride_relative" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Ilija"
      middle_name = "Petrovich"
      last_name   = "Vorchunov"
    }
    "ru" = {
      first_name  = "Илия"
      middle_name = "Петрович"
      last_name   = "Ворчунов"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1763
      end_circa = true
      end_year  = 1808
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> отец невесты
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "ilija_petrovich_vorchunov_and_anisija_ilinichna_vorchunova_m8_1849_bf" {
  partners = [
    geni_profile._1849_01_16_ilija_petrovich_vorchunov_mk_marriages_8_bride_relative.id,
  ]
  children = [
    geni_profile._1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride.id,
  ]
}

# geni_profile._1849_01_16_kosma_fomich_nebyvalov_mk_marriages_8_bride_relative Косма Фомич Небывалов
resource "geni_profile" "_1849_01_16_kosma_fomich_nebyvalov_mk_marriages_8_bride_relative" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Kosma"
      middle_name = "Fomich"
      last_name   = "Nebyvalov"
    }
    "ru" = {
      first_name  = "Косма"
      middle_name = "Фомич"
      last_name   = "Небывалов"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> муж невесты
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "kosma_fomich_nebyvalov_and_anisija_ilinichna_vorchunova_m8_1849_bf" {
  partners = [
    geni_profile._1849_01_16_kosma_fomich_nebyvalov_mk_marriages_8_bride_relative.id,
    geni_profile._1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride.id,
  ]
}

# geni_profile._1849_01_16_mihej_andreevich_sonin_mk_marriages_8_witness_1 Михей Андреевич Сонин
resource "geni_profile" "_1849_01_16_mihej_andreevich_sonin_mk_marriages_8_witness_1" {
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
      year      = 1789
      end_circa = true
      end_year  = 1832
    }
  }
  death = {
    date = {
      range = "after"
      day   = 16
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> поручитель на свадьбе
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1849_01_16_pelagija_ivanovna_sonina_mk_marriages_8_witness_2 Пелагия Ивановна Сонина
resource "geni_profile" "_1849_01_16_pelagija_ivanovna_sonina_mk_marriages_8_witness_2" {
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
      year      = 1789
      end_circa = true
      end_year  = 1832
    }
  }
  death = {
    date = {
      range = "after"
      day   = 16
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> поручитель на свадьбе
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

# geni_profile._1849_01_16_foma_ilich_sonin_mk_marriages_8_rel_1 Фома Ильич Сонин
resource "geni_profile" "_1849_01_16_foma_ilich_sonin_mk_marriages_8_rel_1" {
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
        <strong>МК Обломовка 1849:</strong> муж поручительницы №2
        Комментарий из МК:
        >Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
        EOT
    )
  }
}

resource "geni_union" "foma_ilich_sonin_and_pelagija_ivanovna_sonina_8_1849" {
  partners = [
    geni_profile._1849_01_16_foma_ilich_sonin_mk_marriages_8_rel_1.id,
    geni_profile._1849_01_16_pelagija_ivanovna_sonina_mk_marriages_8_witness_2.id,
  ]
}

resource "geni_document" "marriage_of_zaharija_trofimovich_lezhebokin_and_anisija_ilinichna_vorchunova_m8_1849" {
  title       = "Метрическая книга Обломовка 1849: брак Захария Трофимович Лежебокин и Анисия Ильинична Ворчунова"
  description = <<-EOT
        Метрическая книга Обломовка 1849: брак Захария Трофимович Лежебокин и Анисия Ильинична Ворчунова
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 61
        Лист:
        № записи: 8
    EOT
  text        = <<-EOT
        Метрическая книга 1849: брак Захария Трофимович Лежебокин и Анисия Ильинична Ворчунова
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 61
        Лист:
        № записи: 8

        Дата венчания: 16.1.1849
        Жених: Захария Трофимович Лежебокин 24
        Невеста: Анисия Ильинична Ворчунова 26
        Свидетель 1: Михей Андреевич Сонин
        Свидетель 2: Пелагия Ивановна Сонина

        Комментарий: Имена в МК: Захар Трофимов Лежебокин; Анисья Ильина Ворчунова; Михей Андреев Сонин; Пелагея Ивановна Сонина; Трофим Лукин Лежебокин; Илья Петров Ворчунов; Кузьма Фомин Небывалов; Фома Ильич Сонин
    EOT
  date = {
    day   = 16
    month = 1
    year  = 1849
  }
  labels = [
    "Marriage",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1849_01_16_zaharija_trofimovich_lezhebokin_mk_marriages_8_groom.id,
    geni_profile._1849_01_16_anisija_ilinichna_lezhebokina_mk_marriages_8_bride.id,
    geni_profile._1849_01_16_mihej_andreevich_sonin_mk_marriages_8_witness_1.id,
    geni_profile._1849_01_16_pelagija_ivanovna_sonina_mk_marriages_8_witness_2.id,
    geni_profile._1849_01_16_foma_ilich_sonin_mk_marriages_8_rel_1.id,
  ]
}

# geni_profile._1849_01_23_antipa_savvich_hrapov_mk_marriages_9_groom Антипа Саввич Храпов
resource "geni_profile" "_1849_01_23_antipa_savvich_hrapov_mk_marriages_9_groom" {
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
      circa = true
      year  = 1829
    }
  }
  death = {
    date = {
      range = "after"
      day   = 23
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> жених
        Возраст: 20 лет
        Комментарий из МК:
        >Имена в МК: Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

# geni_profile._1849_01_23_mavra_zaharovna_hrapova_mk_marriages_9_bride Мавра Захаровна Храпова
resource "geni_profile" "_1849_01_23_mavra_zaharovna_hrapova_mk_marriages_9_bride" {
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
      circa = true
      year  = 1831
    }
  }
  death = {
    date = {
      range = "after"
      day   = 23
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1849:</strong> невеста
        Возраст: 18 лет
        Комментарий из МК:
        >Имена в МК: Антип Саввин Храпов; Мавра Захарова
        EOT
    )
  }
}

resource "geni_union" "antipa_savvich_hrapov_and_mavra_zaharovna_m9_1849" {
  partners = [
    geni_profile._1849_01_23_antipa_savvich_hrapov_mk_marriages_9_groom.id,
    geni_profile._1849_01_23_mavra_zaharovna_hrapova_mk_marriages_9_bride.id,
  ]
  marriage = {
    date = {
      day   = 23
      month = 1
      year  = 1849
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
}

resource "geni_document" "marriage_of_antipa_savvich_hrapov_and_mavra_zaharovna_m9_1849" {
  title       = "Метрическая книга Обломовка 1849: брак Антипа Саввич Храпов и Мавра Захаровна"
  description = <<-EOT
        Метрическая книга Обломовка 1849: брак Антипа Саввич Храпов и Мавра Захаровна
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 61
        Лист:
        № записи: 9
    EOT
  text        = <<-EOT
        Метрическая книга 1849: брак Антипа Саввич Храпов и Мавра Захаровна
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 61
        Лист:
        № записи: 9

        Дата венчания: 23.1.1849
        Жених: Антипа Саввич Храпов 20
        Невеста: Мавра Захаровна 18

        Комментарий: Имена в МК: Антип Саввин Храпов; Мавра Захарова
    EOT
  date = {
    day   = 23
    month = 1
    year  = 1849
  }
  labels = [
    "Marriage",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1849_01_23_antipa_savvich_hrapov_mk_marriages_9_groom.id,
    geni_profile._1849_01_23_mavra_zaharovna_hrapova_mk_marriages_9_bride.id,
  ]
}

