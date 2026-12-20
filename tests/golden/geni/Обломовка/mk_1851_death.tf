# geni_profile._1851_05_07_tit_antipovich_hrapov_mk_deaths_4_deceased Тит Антипович Храпов
resource "geni_profile" "_1851_05_07_tit_antipovich_hrapov_mk_deaths_4_deceased" {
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
      circa = true
      month = 5
      year  = 1850
    }
  }
  death = {
    date = {
      day   = 7
      month = 5
      year  = 1851
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  burial = {
    date = {
      day   = 9
      month = 5
      year  = 1851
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
        <strong>МК Обломовка 1851:</strong> умерший
        Возраст: 1 год
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов
        EOT
    )
  }
}

# geni_profile._1851_05_07_savva_ilich_nebyvalov_mk_deaths_4_witness_1 Савва Ильич Небывалов
resource "geni_profile" "_1851_05_07_savva_ilich_nebyvalov_mk_deaths_4_witness_1" {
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
}

# geni_profile._1851_05_07_antipa_savvich_hrapov_mk_deaths_4_relative Антипа Саввич Храпов
resource "geni_profile" "_1851_05_07_antipa_savvich_hrapov_mk_deaths_4_relative" {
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
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1851:</strong> отец умершего
        Комментарий из МК:
        >Имена в МК: Тит; Антип Саввин Храпов
        EOT
    )
  }
}

resource "geni_union" "tit_antipovich_hrapov_and_antipa_savvich_hrapov_d4_1851" {
  partners = [
    geni_profile._1851_05_07_antipa_savvich_hrapov_mk_deaths_4_relative.id,
  ]
  children = [
    geni_profile._1851_05_07_tit_antipovich_hrapov_mk_deaths_4_deceased.id,
  ]
}

resource "geni_document" "death_of_tit_antipovich_hrapov_d4_1851" {
  title       = "Метрическая книга Обломовка 1851: смерть Тит Антипович Храпов"
  description = <<-EOT
        Метрическая книга Обломовка 1851: смерть Тит Антипович Храпов
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 63
        Лист:
        № записи: 4
    EOT
  text        = <<-EOT
        Метрическая книга 1851: смерть Тит Антипович Храпов
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 63
        Лист:
        № записи: 4

        Дата смерти: 7.5.1851
        Умерший: Тит Антипович Храпов 1 год
        Родственник: Антипа Саввич Храпов

        Комментарий: Имена в МК: Тит; Антип Саввин Храпов
    EOT
  date = {
    day   = 7
    month = 5
    year  = 1851
  }
  labels = [
    "Death",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1851_05_07_tit_antipovich_hrapov_mk_deaths_4_deceased.id,
    geni_profile._1851_05_07_antipa_savvich_hrapov_mk_deaths_4_relative.id,
    geni_profile._1851_05_07_savva_ilich_nebyvalov_mk_deaths_4_witness_1.id,
  ]
}

# geni_profile._1851_05_12_juliana_petrovna_hrapova_mk_deaths_6_deceased Юлиана Петровна Храпова
resource "geni_profile" "_1851_05_12_juliana_petrovna_hrapova_mk_deaths_6_deceased" {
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
      circa = true
      month = 5
      year  = 1811
    }
  }
  death = {
    date = {
      day   = 12
      month = 5
      year  = 1851
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  burial = {
    date = {
      day   = 14
      month = 5
      year  = 1851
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
        <strong>МК Обломовка 1851:</strong> умершая
        Возраст: 40 лет
        Комментарий из МК:
        >Имена в МК: Ульяна Петрова Храпова; Петр Ильин Храпов
        EOT
    )
  }
}

# geni_profile._1851_05_12_petr_ilich_hrapov_mk_deaths_6_relative Петр Ильич Храпов
resource "geni_profile" "_1851_05_12_petr_ilich_hrapov_mk_deaths_6_relative" {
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
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Обломовка 1851:</strong> муж умершей
        Комментарий из МК:
        >Имена в МК: Ульяна Петрова Храпова; Петр Ильин Храпов
        EOT
    )
  }
}

resource "geni_union" "juliana_petrovna_hrapova_and_petr_ilich_hrapov_d6_1851" {
  partners = [
    geni_profile._1851_05_12_petr_ilich_hrapov_mk_deaths_6_relative.id,
    geni_profile._1851_05_12_juliana_petrovna_hrapova_mk_deaths_6_deceased.id,
  ]
}

resource "geni_document" "death_of_juliana_petrovna_hrapova_d6_1851" {
  title       = "Метрическая книга Обломовка 1851: смерть Юлиана Петровна Храпова"
  description = <<-EOT
        Метрическая книга Обломовка 1851: смерть Юлиана Петровна Храпова
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 63
        Лист:
        № записи: 6
    EOT
  text        = <<-EOT
        Метрическая книга 1851: смерть Юлиана Петровна Храпова
        Архив: ГА Глуповской области
        Фонд: 21
        Опись: 4
        Дело: 63
        Лист:
        № записи: 6

        Дата смерти: 12.5.1851
        Умерший: Юлиана Петровна Храпова 40 лет
        Родственник: Петр Ильич Храпов

        Комментарий: Имена в МК: Ульяна Петрова Храпова; Петр Ильин Храпов
    EOT
  date = {
    day   = 12
    month = 5
    year  = 1851
  }
  labels = [
    "Death",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1851_05_12_juliana_petrovna_hrapova_mk_deaths_6_deceased.id,
    geni_profile._1851_05_12_petr_ilich_hrapov_mk_deaths_6_relative.id,
  ]
}

