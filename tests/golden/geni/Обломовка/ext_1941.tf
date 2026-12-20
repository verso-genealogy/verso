# geni_profile._1941_07_03_ioann_glebovich_vorchunov_ext_pn_1_external Иоанн Глебович Ворчунов
resource "geni_profile" "_1941_07_03_ioann_glebovich_vorchunov_ext_pn_1_external" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Ioann"
      middle_name = "Glebovich"
      last_name   = "Vorchunov"
    }
    "ru" = {
      first_name  = "Иоанн"
      middle_name = "Глебович"
      last_name   = "Ворчунов"
    }
  }
  current_residence = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1921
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
        <strong>Память народа (проект Минобороны РФ)</strong>
        EOT
    )
  }
}

resource "geni_document" "velikaja_otechestvennaja_vojna_ioann_glebovich_vorchunov_1_1941" {
  title       = "Память народа (проект Минобороны РФ): Иоанн Глебович Ворчунов"
  content_type = "image/jpg"
  file_name    = "card_1001_a.jpg"
  file         = filebase64("${path.module}/scans/card_1001_a.jpg")
  description = <<-EOT
        Память народа (проект Минобороны РФ): Иоанн Глебович Ворчунов
        Возраст: 20 лет
        Год рождения: 1921
        Место: деревня Обломовка, Неспешинский уезд, Неурожайская губерния, Россия
        Онлайн-просмотр: https://example.org/cards/person-1001
    EOT
  date = {
    day   = 3
    month = 7
    year  = 1941
  }
  labels = [
    "Military",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1941_07_03_ioann_glebovich_vorchunov_ext_pn_1_external.id,
  ]
}

resource "geni_document" "velikaja_otechestvennaja_vojna_ioann_glebovich_vorchunov_1_1941_2" {
  title       = "Память народа (проект Минобороны РФ): Иоанн Глебович Ворчунов (скан 2)"
  content_type = "image/jpg"
  file_name    = "card_1001_b.jpg"
  file         = filebase64("${path.module}/scans/card_1001_b.jpg")
  description = <<-EOT
        Дополнительный скан к документу «Память народа (проект Минобороны РФ)»: Иоанн Глебович Ворчунов.
        Онлайн-просмотр: https://example.org/cards/person-1001
    EOT
  date = {
    day   = 3
    month = 7
    year  = 1941
  }
  labels = [
    "Military",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1941_07_03_ioann_glebovich_vorchunov_ext_pn_1_external.id,
  ]
}

# geni_profile._1941_08_09_petr_glebovich_vorchunov_ext_pn_2_external Петр Глебович Ворчунов
resource "geni_profile" "_1941_08_09_petr_glebovich_vorchunov_ext_pn_2_external" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Petr"
      middle_name = "Glebovich"
      last_name   = "Vorchunov"
    }
    "ru" = {
      first_name  = "Петр"
      middle_name = "Глебович"
      last_name   = "Ворчунов"
    }
  }
  current_residence = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1923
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
        <strong>Память народа (проект Минобороны РФ)</strong>
        EOT
    )
  }
}

resource "geni_document" "velikaja_otechestvennaja_vojna_petr_glebovich_vorchunov_2_1941" {
  title       = "Память народа (проект Минобороны РФ): Петр Глебович Ворчунов"
  content_type = "text/html"
  source_url   = "https://example.org/cards/person-1002"
  description = <<-EOT
        Память народа (проект Минобороны РФ): Петр Глебович Ворчунов
        Возраст: 18 лет
        Год рождения: 1923
        Место: деревня Обломовка, Неспешинский уезд, Неурожайская губерния, Россия
    EOT
  date = {
    day   = 9
    month = 8
    year  = 1941
  }
  labels = [
    "Military",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1941_08_09_petr_glebovich_vorchunov_ext_pn_2_external.id,
  ]
}

