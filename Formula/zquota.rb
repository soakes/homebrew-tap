class Zquota < Formula
  include Language::Python::Shebang

  desc "Z.ai quota monitor with terminal and JSON output"
  homepage "https://github.com/soakes/zquota"
  url "https://github.com/soakes/zquota/releases/download/v0.1.5/zquota-0.1.5.tar.gz"
  sha256 "c42be20add9bfee76815772a03d24db2ef3d9c864c6295fd6725fd28bd7507c8"
  license "MIT"

  depends_on "python@3.13"

  def install
    rewrite_shebang detected_python_shebang, "zquota.py"
    bin.install "zquota.py" => "zquota"
  end

  test do
    assert_match "usage", shell_output("#{bin}/zquota --help")
    assert_match version.to_s, shell_output("#{bin}/zquota --version")
  end
end
