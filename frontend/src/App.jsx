import { useState } from "react";
import axios from "axios";
import {
  Upload,
  FileText,
  CheckCircle,
  Download,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";

function App() {
  const [files, setFiles] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  const handleFileChange = (event) => {
    setFiles(Array.from(event.target.files));
    setMessage("");
  };

  const uploadFiles = async () => {
    if (files.length === 0) {
      setMessage("Please select at least one file.");
      return;
    }

    setLoading(true);
    setMessage("Uploading files...");

    try {
      const formData = new FormData();

      files.slice(0, 5).forEach((file, index) => {
        formData.append(`file${index + 1}`, file);
      });

      const response = await axios.post(
        `${API_BASE}/files/upload-bulk`,
        formData
      );

      const uploadedJobs = response.data.uploaded.map((item) => ({
        job_id: item.job_id,
        original_filename: item.original_filename,
        suggested_name: "",
        confidence: "",
        status: item.status,
      }));

      setJobs(uploadedJobs);
      setMessage(`Uploaded ${response.data.uploaded_count} file(s) successfully.`);
    } catch (error) {
      console.error("Upload error:", error);
      setMessage(
        error.response?.data?.detail ||
          error.message ||
          "Upload failed. Please check backend connection."
      );
    } finally {
      setLoading(false);
    }
  };

  const processFiles = async () => {
    if (jobs.length === 0) {
      setMessage("No uploaded jobs to process.");
      return;
    }

    setLoading(true);
    setMessage("Processing files...");

    try {
      const jobIds = jobs.map((job) => job.job_id);

      const response = await axios.post(`${API_BASE}/files/process-bulk`, {
        job_ids: jobIds,
      });

      const processedJobs = response.data.results.map((item) => ({
        job_id: item.job_id,
        original_filename: item.original_filename || "",
        suggested_name: item.suggested_name || "",
        confidence: item.confidence ?? "",
        status: item.status,
      }));

      setJobs(processedJobs);
      setMessage("Processing completed. Please review suggested filenames.");
    } catch (error) {
      console.error("Process error:", error);
      setMessage(
        error.response?.data?.detail ||
          error.message ||
          "Processing failed. Please check backend connection."
      );
    } finally {
      setLoading(false);
    }
  };

  const updateSuggestedName = (jobId, value) => {
    setJobs((currentJobs) =>
      currentJobs.map((job) =>
        job.job_id === jobId ? { ...job, suggested_name: value } : job
      )
    );
  };

  const finalizeFiles = async () => {
    if (jobs.length === 0) {
      setMessage("No jobs available to finalize.");
      return;
    }

    setLoading(true);
    setMessage("Finalizing files...");

    try {
      const finalized = [];

      for (const job of jobs) {
        if (!job.suggested_name || job.suggested_name.trim() === "") {
          finalized.push({
            ...job,
            status: "needs_review",
          });
          continue;
        }

        const response = await axios.post(`${API_BASE}/files/finalize/${job.job_id}`, {
          final_filename: job.suggested_name,
        });

        finalized.push({
          ...job,
          suggested_name: response.data.final_filename,
          status: response.data.status,
        });
      }

      setJobs(finalized);
      setMessage("Files finalized successfully. Files without names were marked for review.");
    } catch (error) {
      console.error("Finalize error:", error);
      setMessage(
        error.response?.data?.detail ||
          error.message ||
          "Finalize failed. Please check filenames."
      );
    } finally {
      setLoading(false);
    }
  };

  const downloadZip = async () => {
    if (jobs.length === 0) {
      setMessage("No finalized files available.");
      return;
    }

    try {
      const jobIds = jobs.map((job) => job.job_id);

      const response = await axios.post(
        `${API_BASE}/files/download-zip`,
        { job_ids: jobIds },
        { responseType: "blob" }
      );

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "DocuStandard_Renamed_Files.zip");
      document.body.appendChild(link);
      link.click();
      link.remove();

      setMessage("ZIP downloaded successfully.");
    } catch (error) {
      console.error("ZIP error:", error);
      setMessage("ZIP download failed. Finalize files first.");
    }
  };

  const downloadAudit = async () => {
    try {
      const response = await axios.get(`${API_BASE}/files/audit-report`, {
        responseType: "blob",
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "DocuStandard_Audit_Report.csv");
      document.body.appendChild(link);
      link.click();
      link.remove();

      setMessage("Audit report downloaded.");
    } catch (error) {
      console.error("Audit error:", error);
      setMessage("Audit report download failed.");
    }
  };

  return (
    <div className="page">
      <header className="header">
        <div>
          <h1>DocuStandard</h1>
          <p>Privacy-first document naming standardization system</p>
        </div>

        <div className="security-badge">
          <ShieldCheck size={18} />
          Local Processing
        </div>
      </header>

      <main className="layout">
        <section className="card hero-card">
          <div>
            <p className="eyebrow">Secure Document Operations</p>
            <h2>Standardize external document filenames before backup.</h2>
            <p>
              Upload files, generate structured names, review suggestions, finalize approved names,
              and export a ZIP package with an audit record.
            </p>
          </div>
        </section>

        <section className="card upload-card">
          <div className="section-title">
            <Upload size={22} />
            <div>
              <h2>1. Document Intake</h2>
              <p>Select up to 5 files for this test version.</p>
            </div>
          </div>

          <input
            className="file-input"
            type="file"
            multiple
            accept=".pdf,.docx,.xlsx"
            onChange={handleFileChange}
          />

          <div className="selected-files">
            {files.length === 0 ? (
              <span>No files selected</span>
            ) : (
              files.map((file) => <span key={file.name}>{file.name}</span>)
            )}
          </div>

          <button onClick={uploadFiles} disabled={loading}>
            Upload Files
          </button>
        </section>

        <section className="card actions-card">
          <div className="section-title">
            <RefreshCw size={22} />
            <div>
              <h2>2. Processing Workflow</h2>
              <p>Process, review, finalize, and export renamed files.</p>
            </div>
          </div>

          <div className="action-grid">
            <button onClick={processFiles} disabled={loading || jobs.length === 0}>
              Process Files
            </button>

            <button onClick={finalizeFiles} disabled={loading || jobs.length === 0}>
              Finalize Names
            </button>

            <button onClick={downloadZip} disabled={jobs.length === 0}>
              <Download size={16} />
              Download ZIP
            </button>

            <button onClick={downloadAudit}>
              <FileText size={16} />
              Download Audit CSV
            </button>
          </div>
        </section>

        <section className="card table-card">
          <div className="section-title">
            <CheckCircle size={22} />
            <div>
              <h2>3. Review & Approval</h2>
              <p>Edit suggested filenames before finalizing.</p>
            </div>
          </div>

          {jobs.length === 0 ? (
            <div className="empty-state">
              Uploaded files will appear here for review.
            </div>
          ) : (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Job ID</th>
                    <th>Original Filename</th>
                    <th>Suggested / Final Filename</th>
                    <th>Confidence</th>
                    <th>Status</th>
                  </tr>
                </thead>

                <tbody>
                  {jobs.map((job) => (
                    <tr key={job.job_id}>
                      <td>{job.job_id}</td>

                      <td>{job.original_filename}</td>

                      <td>
                        <input
                          value={job.suggested_name}
                          placeholder="Enter final filename"
                          onChange={(event) =>
                            updateSuggestedName(job.job_id, event.target.value)
                          }
                        />
                      </td>

                      <td>
                        {job.confidence !== ""
                          ? `${Math.round(job.confidence * 100)}%`
                          : "-"}
                      </td>

                      <td>
                        <span className={`status ${job.status}`}>
                          {job.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {message && <div className="message">{message}</div>}
      </main>
    </div>
  );
}

export default App;