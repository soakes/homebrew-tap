class AnsibleTools < Formula
  include Language::Python::Virtualenv

  desc "View and set inline !vault values in Ansible YAML files"
  homepage "https://github.com/soakes/ansible-tools"
  url "https://github.com/soakes/ansible-tools/releases/download/v1.0.1/ansible_tools-1.0.1.tar.gz"
  sha256 "3a87c7392cd383a4384b94d62e53c9f4cfb8311aaea919c3f82de9cdd88b8dd5"
  license "MIT"

  depends_on "ansible"
  depends_on "python@3.15"

  resource "ruamel.yaml" do
    url "https://files.pythonhosted.org/packages/c7/3b/ebda527b56beb90cb7652cb1c7e4f91f48649fbcd8d2eb2fb6e77cd3329b/ruamel_yaml-0.19.1.tar.gz"
    sha256 "53eb66cd27849eff968ebf8f0bf61f46cdac2da1d1f3576dd4ccee9b25c31993"
  end

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/avv --version")
    (testpath/"vault-password").write "a throwaway password\n"
    (testpath/"value").write "not a real secret"
    (testpath/"vars.yml").write "app_user: deploy\n"
    vault = ["--vault-password-file", testpath/"vault-password"]
    system bin/"avs", *vault, "--from-file", testpath/"value", testpath/"vars.yml", "app_password"
    assert_match "app_password: !vault |", (testpath/"vars.yml").read
    assert_match "app_password: not a real secret",
                 shell_output("#{bin}/avv #{vault.join(" ")} #{testpath}/vars.yml")
  end
end
