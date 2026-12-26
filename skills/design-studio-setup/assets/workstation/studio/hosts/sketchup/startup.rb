# encoding: UTF-8
# Generated once for a unique document. Timer keeps all API calls on the UI thread.
require 'json'
require 'digest/sha2'
root = File.expand_path(File.dirname(__FILE__))
seed = '__SEED__'
receipt = File.join(root, '_receipt.json')
fired = false
UI.start_timer(1.5, false) do
  next if fired
  fired = true
  state = { ok: false, pid: Process.pid, seed: seed, version: Sketchup.version }
  begin
    raise 'Startup expired; create a fresh job' if Time.now.to_i > __DEADLINE__
    raise 'Job has already run' if File.exist?(receipt)
    m = Sketchup.active_model
    raise 'No model loaded' unless m
    raise 'Wrong document; refused' if m.path.empty? || !File.identical?(m.path, File.join(root, seed))
    raise 'Document already edited; refused' if m.modified? || m.active_path
    source = File.join(root, 'input.rb')
    raise 'Job script changed after submission' unless Digest::SHA256.file(source).hexdigest == '__DIGEST__'
    raise 'STUDIO_DIR already defined' if Object.const_defined?(:STUDIO_DIR)
    Object.const_set(:STUDIO_DIR, root.freeze)
    begin
      Kernel.load(source, true)
    ensure
      Object.send(:remove_const, :STUDIO_DIR)
    end
    state[:ok] = true
    state[:entities] = m.entities.size
    state[:model] = m.path
  rescue StandardError, ScriptError => e
    state[:error] = "#{e.class}: #{e.message}"
    state[:trace] = e.backtrace&.first(5)
  ensure
    unless File.exist?(receipt)
      File.binwrite(receipt + '.tmp', JSON.generate(state))
      File.rename(receipt + '.tmp', receipt)
    end
  end
end
