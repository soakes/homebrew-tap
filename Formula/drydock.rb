class Drydock < Formula
  desc "Prunes unused Docker images, build cache and volumes on a schedule"
  homepage "https://github.com/soakes/drydock"
  url "https://github.com/soakes/drydock/releases/download/v0.1.2/drydock-0.1.2.tar.gz"
  sha256 "29ed428bcdbd4a7bd83edefa063de579e55ae0a987d41dc038361f90b050b2c1"
  license "MIT"

  depends_on :macos

  def install
    inreplace "drydock", /^LOG_FILE_DEFAULT=""$/, "LOG_FILE_DEFAULT=\"#{var}/log/drydock.log\""
    bin.install "drydock"
  end

  def caveats
    <<~EOS
      Start the hourly check, which also runs at login and after sleep:
        brew services start drydock

      A prune removes every stopped container, unused network, image no
      container uses, unused volume (named ones too) and all build cache.
      Settings go in ~/.config/drydock/config, which the first run
      creates with every setting commented out at its default.
      Check on it with: drydock status
    EOS
  end

  service do
    run [opt_bin/"drydock"]
    run_type :cron
    cron "0 * * * *"
    run_at_load true
    process_type :background
    environment_variables DRYDOCK_LOG: var/"log/drydock.log"
    log_path var/"log/drydock.log"
    error_log_path var/"log/drydock.log"
  end

  test do
    assert_match "drydock #{version}", shell_output("#{bin}/drydock --version")
  end
end
