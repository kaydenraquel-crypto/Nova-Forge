"use client"

import { useState } from 'react'
import { ArtifactBrowser, ArtifactFile, ArtifactVersion } from '@/components/Artifacts/ArtifactBrowser'

// Mock artifact data for demonstration
const mockArtifacts: ArtifactFile[] = [
  {
    id: 'a1',
    name: 'project-documentation.pdf',
    path: '/docs/project-documentation.pdf',
    type: 'file',
    size: 2048576,
    lastModified: '2024-02-15T10:30:00Z',
    version: '2.1.0',
    tags: ['documentation', 'pdf'],
    description: 'Complete project documentation with architecture diagrams',
    author: 'Alice Johnson',
    mimeType: 'application/pdf',
    checksum: 'sha256:abc123...'
  },
  {
    id: 'a2',
    name: 'source-code-archive.zip',
    path: '/releases/v2.0.0/source-code-archive.zip',
    type: 'file',
    size: 15728640,
    lastModified: '2024-02-14T15:20:00Z',
    version: '2.0.0',
    tags: ['source', 'archive', 'release'],
    description: 'Complete source code archive for version 2.0.0',
    author: 'Bob Smith',
    mimeType: 'application/zip',
    checksum: 'sha256:def456...'
  },
  {
    id: 'a3',
    name: 'test-results.json',
    path: '/reports/test-results.json',
    type: 'file',
    size: 524288,
    lastModified: '2024-02-15T09:45:00Z',
    version: '1.5.2',
    tags: ['testing', 'report', 'json'],
    description: 'Automated test results and coverage report',
    author: 'Carol Davis',
    mimeType: 'application/json',
    checksum: 'sha256:ghi789...'
  },
  {
    id: 'a4',
    name: 'deployment-logs.txt',
    path: '/logs/deployment-logs.txt',
    type: 'file',
    size: 1048576,
    lastModified: '2024-02-15T08:30:00Z',
    version: '1.0.0',
    tags: ['logs', 'deployment', 'production'],
    description: 'Production deployment logs with error tracking',
    author: 'David Wilson',
    mimeType: 'text/plain',
    checksum: 'sha256:jkl012...'
  },
  {
    id: 'a5',
    name: 'api-specification.yaml',
    path: '/docs/api/api-specification.yaml',
    type: 'file',
    size: 262144,
    lastModified: '2024-02-13T14:20:00Z',
    version: '3.1.0',
    tags: ['api', 'openapi', 'specification'],
    description: 'OpenAPI 3.0 specification for REST API endpoints',
    author: 'Emily Brown',
    mimeType: 'application/yaml',
    checksum: 'sha256:mno345...'
  },
  {
    id: 'a6',
    name: 'database-schema.sql',
    path: '/database/schema/database-schema.sql',
    type: 'file',
    size: 131072,
    lastModified: '2024-02-12T16:45:00Z',
    version: '2.3.0',
    tags: ['database', 'schema', 'sql'],
    description: 'Complete database schema with indexes and constraints',
    author: 'Frank Miller',
    mimeType: 'application/sql',
    checksum: 'sha256:pqr678...'
  },
  {
    id: 'a7',
    name: 'build-artifacts',
    path: '/builds/v2.0.0',
    type: 'directory',
    lastModified: '2024-02-14T12:00:00Z',
    version: '2.0.0',
    tags: ['build', 'artifacts'],
    description: 'Build artifacts and compiled binaries',
    author: 'System',
    children: [
      {
        id: 'a7-1',
        name: 'application.jar',
        path: '/builds/v2.0.0/application.jar',
        type: 'file',
        size: 8388608,
        lastModified: '2024-02-14T12:00:00Z',
        version: '2.0.0',
        tags: ['jar', 'java', 'executable'],
        parent: 'a7',
        mimeType: 'application/java-archive'
      }
    ]
  },
  {
    id: 'a8',
    name: 'configuration.yaml',
    path: '/config/production/configuration.yaml',
    type: 'file',
    size: 16384,
    lastModified: '2024-02-15T11:30:00Z',
    version: '1.8.0',
    tags: ['config', 'production', 'yaml'],
    description: 'Production environment configuration',
    author: 'Grace Lee',
    mimeType: 'application/yaml',
    checksum: 'sha256:stu901...'
  }
]

export default function ArtifactsPage() {
  const [selectedFile, setSelectedFile] = useState<ArtifactFile | undefined>()

  const handleFileSelect = (file: ArtifactFile) => {
    setSelectedFile(file)
  }

  const handleFileDownload = (file: ArtifactFile) => {
    // Simulate download
    console.log('Downloading file:', file.name)
    // In real implementation, this would trigger actual download
  }

  const handleFileUpload = (files: File[]) => {
    // Simulate upload
    console.log('Uploading files:', files.map(f => f.name))
    // In real implementation, this would handle file upload
  }

  const handleFileDelete = (file: ArtifactFile) => {
    // Simulate delete
    console.log('Deleting file:', file.name)
    // In real implementation, this would delete the file
  }

  const handleVersionSelect = (file: ArtifactFile, version: ArtifactVersion) => {
    console.log('Selected version:', version.version, 'for file:', file.name)
    // In real implementation, this would load the specific version
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Artifact Browser</h1>
        <p className="text-gray-600">
          Browse, manage, and analyze project artifacts with version history and diff viewing capabilities.
        </p>
      </div>

      <ArtifactBrowser
        artifacts={mockArtifacts}
        onFileSelect={handleFileSelect}
        onFileDownload={handleFileDownload}
        onFileUpload={handleFileUpload}
        onFileDelete={handleFileDelete}
        onVersionSelect={handleVersionSelect}
        currentFile={selectedFile}
        allowUpload={true}
        allowDelete={true}
        showVersionHistory={true}
        className="w-full"
      />

      {selectedFile && (
        <div className="mt-8 p-4 bg-blue-50 rounded-lg border border-blue-200">
          <h3 className="text-lg font-semibold text-blue-900 mb-2">Selected File</h3>
          <div className="text-sm text-blue-800">
            <p><strong>Name:</strong> {selectedFile.name}</p>
            <p><strong>Path:</strong> {selectedFile.path}</p>
            <p><strong>Size:</strong> {selectedFile.size ? `${(selectedFile.size / 1024 / 1024).toFixed(2)} MB` : 'Unknown'}</p>
            <p><strong>Version:</strong> {selectedFile.version}</p>
            <p><strong>Last Modified:</strong> {new Date(selectedFile.lastModified).toLocaleString()}</p>
            {selectedFile.description && (
              <p><strong>Description:</strong> {selectedFile.description}</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}