module.exports = {
  testDir: "tests/electron",
  timeout: 45000,
  workers: 1,
  reporter: "list",
  use: { trace: "retain-on-failure" },
};
